#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
agency_pitch_deck_builder.py — Xuất bộ Slide HTML thuyết trình chiến dịch khách hàng
chuẩn Agency sang trọng (1 file HTML tự chạy offline, 0 phụ thuộc ngoài).

Tính năng:
  • Điều khiển mượt: phím Mũi tên (←/→/↑/↓), Space / Shift+Space, Home/End, cuộn hoặc vuốt chạm.
  • Ngăn kéo Speaker Notes (phím S hoặc nút Notes): ghi chú thuyết trình + gợi ý slide tiếp theo,
    cho phép chỉnh sửa trực tiếp và tự lưu theo từng slide vào localStorage.
  • Nhúng video <video controls> chuẩn cả khung ngang 16:9 và khung dọc Reels/TikTok 9:16,
    tự động tạm dừng mọi video/audio khi chuyển slide để không lọt tiếng.
  • Thanh tiến trình mượt (cubic-bezier) + chế độ lưới tổng quan (phím G) + toàn màn hình (phím F).
  • Hỗ trợ 8 layout Agency chuyên dụng: hero, metrics, hooks/cards, video, split, timeline, table, cta.

Ví dụ:
  python -X utf8 agency_pitch_deck_builder.py --spec-json pitch.json --out-html pitch_deck.html
  python -X utf8 agency_pitch_deck_builder.py --write-sample-spec sample_pitch.json
  python -X utf8 agency_pitch_deck_builder.py --self-test
"""
from __future__ import annotations

import argparse
import html
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:  # pragma: no cover
        pass

THEMES: dict[str, dict[str, str]] = {
    "obsidian-gold": {
        "bg": "#080A0F",
        "surface": "#111520",
        "surface2": "#171C2B",
        "border": "rgba(232, 193, 102, 0.22)",
        "border_soft": "rgba(255, 255, 255, 0.09)",
        "text": "#F7F8FA",
        "muted": "#A3AEC2",
        "accent": "#E8C166",
        "accent2": "#F8E39B",
        "accent_ink": "#15120A",
        "glow1": "rgba(232, 193, 102, 0.16)",
        "glow2": "rgba(56, 189, 248, 0.10)",
    },
    "emerald-pharma": {
        "bg": "#06110E",
        "surface": "#0C1D18",
        "surface2": "#122821",
        "border": "rgba(94, 234, 212, 0.22)",
        "border_soft": "rgba(255, 255, 255, 0.10)",
        "text": "#F2FBF8",
        "muted": "#9FC2B7",
        "accent": "#2DD4BF",
        "accent2": "#FACC15",
        "accent_ink": "#041612",
        "glow1": "rgba(45, 212, 191, 0.16)",
        "glow2": "rgba(250, 204, 21, 0.10)",
    },
    "ivory-editorial": {
        "bg": "#F7F4EE",
        "surface": "#FFFFFF",
        "surface2": "#EFEAE0",
        "border": "rgba(161, 114, 34, 0.25)",
        "border_soft": "rgba(22, 24, 29, 0.10)",
        "text": "#17191E",
        "muted": "#5E6573",
        "accent": "#B37D1E",
        "accent2": "#D9A441",
        "accent_ink": "#FFFFFF",
        "glow1": "rgba(179, 125, 30, 0.10)",
        "glow2": "rgba(30, 64, 175, 0.06)",
    },
}


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def safe_json_for_script(obj: Any) -> str:
    return (
        json.dumps(obj, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _normalize_media_src(src: str) -> str:
    s = (src or "").strip()
    if len(s) >= 3 and s[1] == ":" and s[2] in ("\\", "/"):
        return "file:///" + s.replace("\\", "/")
    return s


def _render_tags(tags: list[Any] | None) -> str:
    if not tags:
        return ""
    chips = "".join(f'<span class="pill">{esc(t)}</span>' for t in tags)
    return f'<div class="pill-row">{chips}</div>'


def _render_bullets(items: list[Any] | None) -> str:
    if not items:
        return ""
    lis = []
    for it in items:
        if isinstance(it, dict):
            lead = esc(it.get("label") or it.get("title") or "")
            body = esc(it.get("text") or it.get("desc") or "")
            lis.append(f'<li><strong>{lead}:</strong> {body}</li>' if lead else f'<li>{body}</li>')
        else:
            lis.append(f'<li>{esc(it)}</li>')
    return f'<ul class="clean-list">{"".join(lis)}</ul>'


def _render_video_box(v: Any, idx: int) -> str:
    if not v:
        return ""
    if isinstance(v, str):
        v = {"src": v}
    src = esc(_normalize_media_src(v.get("src") or ""))
    poster = esc(_normalize_media_src(v.get("poster") or ""))
    caption = esc(v.get("caption") or "")
    aspect = str(v.get("aspect") or v.get("orientation") or "16:9").lower()
    is_vert = aspect in ("9:16", "vertical", "reels", "tiktok", "shorts")
    cls = "video-frame is-vertical" if is_vert else "video-frame is-horizontal"
    attrs = ['controls', 'playsinline', 'preload="metadata"']
    if poster:
        attrs.append(f'poster="{poster}"')
    if v.get("loop"):
        attrs.append("loop")
    if v.get("muted"):
        attrs.append("muted")
    if v.get("autoplay"):
        attrs.append('data-autoplay="1"')
    cap_html = f'<div class="video-cap">{caption}</div>' if caption else ""
    return (
        f'<figure class="{cls}">'
        f'  <div class="video-shell">'
        f'    <video id="deck-vid-{idx}" {" ".join(attrs)} src="{src}">'
        f'      Trình duyệt không hỗ trợ thẻ video HTML5.'
        f'    </video>'
        f'  </div>'
        f'  {cap_html}'
        f'</figure>'
    )


def _slide_header(slide: dict[str, Any], default_eyebrow: str = "") -> str:
    eyebrow = esc(slide.get("eyebrow") or default_eyebrow)
    title = esc(slide.get("title") or "Slide")
    subtitle = esc(slide.get("subtitle") or "")
    eb_html = f'<div class="eyebrow">{eyebrow}</div>' if eyebrow else ""
    sub_html = f'<p class="subtitle">{subtitle}</p>' if subtitle else ""
    return f'<header class="slide-head">{eb_html}<h2 class="slide-title">{title}</h2>{sub_html}</header>'


def _render_body(slide: dict[str, Any], idx: int, deck: dict[str, Any]) -> str:
    layout = str(slide.get("layout") or "content").lower()

    if layout in ("hero", "cover"):
        badge = esc(slide.get("eyebrow") or deck.get("agency") or "AGENCY CAMPAIGN PROPOSAL")
        client = esc(slide.get("client") or deck.get("client") or "")
        title = esc(slide.get("title") or deck.get("title") or "Chiến Dịch Truyền Thông")
        subtitle = esc(slide.get("subtitle") or "")
        meta = slide.get("meta") or [x for x in [
            f"Khách hàng: {deck['client']}" if deck.get("client") else "",
            f"Thực hiện: {deck['agency']}" if deck.get("agency") else "",
            f"Ngày trình bày: {deck['date']}" if deck.get("date") else "",
        ] if x]
        stats = slide.get("metrics") or slide.get("stats") or []
        stat_html = ""
        if stats:
            cards = "".join(
                f'<div class="mini-kpi"><div class="kpi-val">{esc(s.get("value",""))}</div>'
                f'<div class="kpi-lbl">{esc(s.get("label",""))}</div></div>'
                for s in stats
            )
            stat_html = f'<div class="hero-kpis">{cards}</div>'
        meta_html = "".join(f'<span class="meta-chip">{esc(m)}</span>' for m in meta)
        client_html = f'<div class="hero-client">{client}</div>' if client else ""
        sub_html = f'<p class="hero-sub">{subtitle}</p>' if subtitle else ""
        return (
            '<div class="hero-wrap">'
            f'  <div class="eyebrow">{badge}</div>'
            f'  {client_html}'
            f'  <h1 class="hero-title">{title}</h1>'
            f'  {sub_html}'
            f'  {_render_tags(slide.get("tags"))}'
            f'  {stat_html}'
            f'  <div class="meta-row">{meta_html}</div>'
            '</div>'
        )

    if layout in ("metrics", "kpi"):
        cards = slide.get("metrics") or slide.get("cards") or []
        grid = "".join(
            f'<div class="card kpi-card">'
            f'  <div class="card-tag">{esc(c.get("tag") or "")}</div>'
            f'  <div class="kpi-big">{esc(c.get("value") or "")}</div>'
            f'  <div class="kpi-name">{esc(c.get("label") or c.get("title") or "")}</div>'
            f'  <p class="card-desc">{esc(c.get("desc") or c.get("detail") or "")}</p>'
            f'</div>'
            for c in cards
        )
        return _slide_header(slide, "MỤC TIÊU & KPI") + f'<div class="grid-cards cols-{min(4, max(1, len(cards)))}">{grid}</div>' + _render_bullets(slide.get("bullets"))

    if layout in ("hooks", "angles", "cards", "pillars"):
        cards = slide.get("cards") or slide.get("hooks") or []
        grid = "".join(
            f'<div class="card angle-card">'
            f'  <div class="card-top">'
            f'    <span class="badge">{esc(c.get("badge") or c.get("type") or f"0{i+1}")}</span>'
            f'    <span class="card-tag">{esc(c.get("metric") or c.get("tag") or "")}</span>'
            f'  </div>'
            f'  <h3 class="card-title">{esc(c.get("title") or "")}</h3>'
            f'  <p class="card-desc">{esc(c.get("desc") or c.get("hook") or "")}</p>'
            f'  {_render_bullets(c.get("bullets"))}'
            f'</div>'
            for i, c in enumerate(cards)
        )
        return _slide_header(slide, "CHIẾN LƯỢC NỘI DUNG") + f'<div class="grid-cards cols-{min(3, max(1, len(cards)))}">{grid}</div>'

    if layout in ("video", "showcase", "demo"):
        videos = slide.get("videos") or ([slide["video"]] if slide.get("video") else [])
        v_html = "".join(_render_video_box(v, idx * 10 + j) for j, v in enumerate(videos))
        bullets = _render_bullets(slide.get("bullets") or slide.get("specs"))
        tags = _render_tags(slide.get("tags"))
        callout = slide.get("callout")
        call_html = f'<div class="callout">{esc(callout)}</div>' if callout else ""
        has_side = bool(bullets or tags or callout or slide.get("body"))
        body_txt = f'<p class="lead-p">{esc(slide["body"])}</p>' if slide.get("body") else ""
        if has_side and len(videos) == 1:
            return (
                _slide_header(slide, "DEMO VIDEO SẢN PHẨM")
                + '<div class="video-split">'
                + f'  <div class="video-col">{v_html}</div>'
                + f'  <div class="info-col card">{body_txt}{bullets}{tags}{call_html}</div>'
                + '</div>'
            )
        return _slide_header(slide, "DEMO VIDEO SẢN PHẨM") + f'<div class="video-gallery count-{max(1, len(videos))}">{v_html}</div>' + bullets + tags

    if layout in ("split", "comparison"):
        left = slide.get("left") or {}
        right = slide.get("right") or {}
        cols = []
        for side, fallback_lbl in ((left, "Trước / Phương án A"), (right, "Sau / Phương án Đề xuất")):
            v_block = _render_video_box(side["video"], idx * 10 + len(cols)) if side.get("video") else ""
            cols.append(
                f'<div class="card split-card">'
                f'  <div class="badge">{esc(side.get("badge") or fallback_lbl)}</div>'
                f'  <h3 class="card-title">{esc(side.get("title") or "")}</h3>'
                f'  <p class="card-desc">{esc(side.get("desc") or "")}</p>'
                f'  {_render_bullets(side.get("bullets"))}'
                f'  {v_block}'
                f'</div>'
            )
        return _slide_header(slide, "SO SÁNH & ĐỐI CHIẾU") + f'<div class="split-2">{"".join(cols)}</div>'

    if layout in ("timeline", "roadmap"):
        steps = slide.get("steps") or slide.get("phases") or []
        items = "".join(
            f'<div class="card step-card">'
            f'  <div class="step-num">{esc(st.get("time") or st.get("phase") or f"BƯỚC {i+1:02d}")}</div>'
            f'  <h3 class="card-title">{esc(st.get("title") or "")}</h3>'
            f'  <p class="card-desc">{esc(st.get("desc") or "")}</p>'
            f'  {_render_bullets(st.get("bullets"))}'
            f'</div>'
            for i, st in enumerate(steps)
        )
        return _slide_header(slide, "LỘ TRÌNH TRIỂN KHAI") + f'<div class="timeline-row cols-{min(4, max(1, len(steps)))}">{items}</div>'

    if layout in ("table", "media-plan"):
        tbl = slide.get("table") or {}
        headers = tbl.get("headers") or slide.get("headers") or []
        rows = tbl.get("rows") or slide.get("rows") or []
        th = "".join(f"<th>{esc(h)}</th>" for h in headers)
        tb = "".join(
            "<tr>" + "".join(f"<td>{esc(cell)}</td>" for cell in row) + "</tr>"
            for row in rows
        )
        callout = f'<div class="callout">{esc(slide["callout"])}</div>' if slide.get("callout") else ""
        return (
            _slide_header(slide, "MEDIA PLAN & NGÂN SÁCH")
            + f'<div class="table-wrap card"><table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>'
            + callout
        )

    if layout in ("cta", "closing"):
        actions = _render_bullets(slide.get("bullets") or slide.get("nextSteps"))
        contact = slide.get("contact") or {}
        c_parts = [f"<span><strong>{esc(k)}:</strong> {esc(v)}</span>" for k, v in contact.items() if v]
        c_html = f'<div class="contact-strip">{"".join(c_parts)}</div>' if c_parts else ""
        return (
            '<div class="cta-wrap">'
            + _slide_header(slide, "ĐỀ XUẤT PHÊ DUYỆT")
            + f'<div class="card cta-card">{actions}{_render_tags(slide.get("tags"))}{c_html}</div>'
            + '</div>'
        )

    # fallback content layout
    v_html = _render_video_box(slide["video"], idx * 10) if slide.get("video") else ""
    body_html = f'<p class="lead-p">{esc(slide["body"])}</p>' if slide.get("body") else ""
    return _slide_header(slide) + f'<div class="card content-card">{body_html}{_render_bullets(slide.get("bullets"))}{_render_tags(slide.get("tags"))}{v_html}</div>'


CSS_TEMPLATE = r"""
:root {
  --bg: __BG__;
  --surface: __SURFACE__;
  --surface2: __SURFACE2__;
  --border: __BORDER__;
  --border-soft: __BORDER_SOFT__;
  --text: __TEXT__;
  --muted: __MUTED__;
  --accent: __ACCENT__;
  --accent2: __ACCENT2__;
  --accent-ink: __ACCENT_INK__;
  --glow1: __GLOW1__;
  --glow2: __GLOW2__;
  --font-sans: 'Be Vietnam Pro', 'Montserrat', 'Segoe UI', system-ui, -apple-system, sans-serif;
  --font-serif: 'Playfair Display', 'Georgia', serif;
  --font-mono: 'JetBrains Mono', 'Cascadia Code', ui-monospace, monospace;
}
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 100%; height: 100%; overflow: hidden;
  background: var(--bg); color: var(--text);
  font-family: var(--font-sans);
  -webkit-font-smoothing: antialiased;
}
.ambient {
  position: fixed; inset: 0; pointer-events: none; z-index: 0;
  background:
    radial-gradient(60vw 60vh at 14% 16%, var(--glow1), transparent 70%),
    radial-gradient(50vw 50vh at 86% 84%, var(--glow2), transparent 72%),
    linear-gradient(180deg, rgba(255,255,255,0.015), transparent 35%);
}
.ambient::after {
  content: ""; position: absolute; inset: 0;
  background-image: radial-gradient(var(--border-soft) 1px, transparent 1px);
  background-size: 28px 28px; opacity: 0.45;
}
.progress-track {
  position: fixed; top: 0; left: 0; right: 0; height: 4px; z-index: 90;
  background: rgba(255, 255, 255, 0.06);
}
.progress-fill {
  height: 100%; width: 0%;
  background: linear-gradient(90deg, var(--accent), var(--accent2));
  box-shadow: 0 0 18px var(--glow1);
  transition: width 460ms cubic-bezier(0.22, 1, 0.36, 1);
}
.top-bar {
  position: fixed; top: 14px; left: 28px; right: 28px; z-index: 40;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 12px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted);
  pointer-events: none;
}
.brand-mark { display: inline-flex; align-items: center; gap: 10px; font-weight: 700; color: var(--text); }
.brand-dot {
  width: 9px; height: 9px; border-radius: 999px;
  background: linear-gradient(135deg, var(--accent), var(--accent2));
  box-shadow: 0 0 12px var(--accent);
}
.deck-stage {
  position: relative; z-index: 10; width: 100vw; height: 100vh;
}
.slide {
  position: absolute; inset: 0;
  padding: 58px clamp(28px, 5vw, 84px) 92px;
  display: flex; flex-direction: column; justify-content: center;
  opacity: 0; visibility: hidden; pointer-events: none;
  transform: translateY(14px) scale(0.992);
  transition: opacity 380ms cubic-bezier(0.22, 1, 0.36, 1),
              transform 420ms cubic-bezier(0.22, 1, 0.36, 1),
              visibility 0s linear 380ms;
  overflow-y: auto;
}
.slide.is-active {
  opacity: 1; visibility: visible; pointer-events: auto;
  transform: translateY(0) scale(1);
  transition: opacity 380ms cubic-bezier(0.22, 1, 0.36, 1),
              transform 420ms cubic-bezier(0.22, 1, 0.36, 1),
              visibility 0s;
}
.slide-inner {
  width: min(1240px, 100%); margin: auto; display: flex; flex-direction: column; gap: 22px;
}
.eyebrow {
  display: inline-flex; align-self: flex-start; align-items: center; gap: 8px;
  padding: 6px 14px; border-radius: 999px;
  border: 1px solid var(--border); background: rgba(255,255,255,0.03);
  color: var(--accent); font-size: 12px; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase;
}
.slide-head { display: flex; flex-direction: column; gap: 10px; }
.slide-title {
  font-size: clamp(28px, 3.6vw, 48px); font-weight: 800; line-height: 1.14; letter-spacing: -0.02em;
}
.subtitle, .hero-sub, .lead-p {
  font-size: clamp(15px, 1.4vw, 19px); color: var(--muted); line-height: 1.55; max-width: 78ch;
}
.hero-wrap { display: flex; flex-direction: column; gap: 20px; padding: 12px 0; }
.hero-client { font-size: 15px; font-weight: 600; color: var(--accent2); letter-spacing: 0.06em; text-transform: uppercase; }
.hero-title {
  font-size: clamp(38px, 5.4vw, 70px); font-weight: 900; line-height: 1.07; letter-spacing: -0.025em;
  background: linear-gradient(125deg, var(--text) 18%, var(--accent2) 62%, var(--accent) 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.hero-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 14px; margin-top: 6px; }
.mini-kpi {
  padding: 16px 18px; border-radius: 16px; background: var(--surface);
  border: 1px solid var(--border); backdrop-filter: blur(12px);
}
.kpi-val { font-size: clamp(24px, 2.5vw, 34px); font-weight: 800; color: var(--accent2); }
.kpi-lbl { font-size: 13px; color: var(--muted); margin-top: 4px; }
.meta-row, .pill-row, .contact-strip { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 4px; }
.meta-chip, .pill {
  padding: 6px 13px; border-radius: 999px; font-size: 13px; font-weight: 600;
  background: var(--surface2); border: 1px solid var(--border-soft); color: var(--text);
}
.card {
  background: var(--surface); border: 1px solid var(--border-soft);
  border-radius: 20px; padding: 22px 24px;
  box-shadow: 0 18px 44px rgba(0, 0, 0, 0.24);
}
.angle-card, .kpi-card, .step-card, .split-card {
  display: flex; flex-direction: column; gap: 12px;
  border-color: var(--border);
}
.grid-cards, .timeline-row { display: grid; gap: 18px; }
.cols-1 { grid-template-columns: 1fr; }
.cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.split-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
.card-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.badge {
  display: inline-flex; align-self: flex-start; padding: 4px 11px; border-radius: 8px;
  font-size: 12px; font-weight: 800; letter-spacing: 0.06em; text-transform: uppercase;
  background: linear-gradient(135deg, var(--accent), var(--accent2)); color: var(--accent-ink);
}
.card-tag, .step-num { font-size: 12px; font-weight: 700; color: var(--accent); letter-spacing: 0.08em; text-transform: uppercase; }
.card-title { font-size: 20px; font-weight: 700; line-height: 1.3; }
.card-desc { font-size: 15px; line-height: 1.55; color: var(--muted); }
.kpi-big { font-size: clamp(32px, 3.8vw, 50px); font-weight: 900; color: var(--accent2); line-height: 1.05; }
.kpi-name { font-size: 16px; font-weight: 700; }
.clean-list { list-style: none; display: flex; flex-direction: column; gap: 9px; }
.clean-list li {
  position: relative; padding-left: 18px; font-size: 15px; line-height: 1.5; color: var(--text);
}
.clean-list li::before {
  content: ""; position: absolute; left: 0; top: 0.58em;
  width: 7px; height: 7px; border-radius: 999px; background: var(--accent);
}
.callout {
  padding: 14px 18px; border-radius: 14px; border-left: 4px solid var(--accent);
  background: rgba(232, 193, 102, 0.08); font-size: 15px; font-weight: 600; line-height: 1.5;
}
/* Video */
.video-split { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 22px; align-items: center; }
.video-gallery { display: grid; gap: 18px; align-items: start; justify-items: center; }
.video-gallery.count-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.video-gallery.count-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.video-frame { width: 100%; display: flex; flex-direction: column; align-items: center; gap: 10px; }
.video-frame.is-horizontal .video-shell {
  width: 100%; aspect-ratio: 16 / 9; border-radius: 18px; overflow: hidden;
  border: 1px solid var(--border); background: #000; box-shadow: 0 22px 50px rgba(0,0,0,0.45);
}
.video-frame.is-vertical .video-shell {
  width: min(300px, 100%); max-height: 58vh; aspect-ratio: 9 / 16;
  border-radius: 26px; overflow: hidden; padding: 6px;
  border: 2px solid var(--border); background: #05070B; box-shadow: 0 24px 55px rgba(0,0,0,0.55);
}
.video-shell video { width: 100%; height: 100%; display: block; object-fit: contain; border-radius: inherit; background: #000; }
.video-cap { font-size: 13px; color: var(--muted); text-align: center; }
.info-col { display: flex; flex-direction: column; gap: 16px; }
/* Table */
.table-wrap { overflow-x: auto; padding: 8px 16px; }
table { width: 100%; border-collapse: collapse; font-size: 15px; }
th, td { padding: 13px 14px; text-align: left; border-bottom: 1px solid var(--border-soft); }
th { color: var(--accent); font-size: 12px; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; }
tr:last-child td { border-bottom: none; }
.cta-wrap { display: flex; flex-direction: column; gap: 22px; max-width: 860px; margin: 0 auto; width: 100%; }
.cta-card { display: flex; flex-direction: column; gap: 16px; border-color: var(--border); }
/* Bottom HUD */
.hud {
  position: fixed; bottom: 18px; left: 50%; transform: translateX(-50%); z-index: 60;
  display: flex; align-items: center; gap: 8px; padding: 7px 12px;
  border-radius: 999px; background: rgba(15, 19, 28, 0.84);
  border: 1px solid var(--border); backdrop-filter: blur(16px);
  box-shadow: 0 12px 34px rgba(0,0,0,0.45); color: #F7F8FA;
}
.hud-btn {
  border: 0; background: transparent; color: inherit; cursor: pointer;
  padding: 7px 12px; border-radius: 999px; font: 600 13px/1 var(--font-sans);
  display: inline-flex; align-items: center; gap: 6px; transition: background 180ms ease;
}
.hud-btn:hover { background: rgba(255,255,255,0.11); }
.hud-btn.is-on { background: var(--accent); color: var(--accent-ink); }
.hud-count { font-family: var(--font-mono); font-size: 13px; padding: 0 8px; color: var(--accent2); }
.hud-sep { width: 1px; height: 18px; background: rgba(255,255,255,0.16); }
/* Speaker Notes Drawer */
.notes-drawer {
  position: fixed; right: 20px; bottom: 76px; width: min(460px, calc(100vw - 40px)); z-index: 75;
  background: rgba(13, 17, 26, 0.94); color: #F7F8FA;
  border: 1px solid var(--border); border-radius: 20px; padding: 18px 20px;
  backdrop-filter: blur(18px); box-shadow: 0 24px 60px rgba(0,0,0,0.6);
  display: flex; flex-direction: column; gap: 10px;
  opacity: 0; pointer-events: none; transform: translateY(18px) scale(0.98);
  transition: opacity 240ms ease, transform 240ms cubic-bezier(0.22, 1, 0.36, 1);
}
.notes-drawer.is-open { opacity: 1; pointer-events: auto; transform: translateY(0) scale(1); }
.notes-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.notes-head strong { font-size: 13px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent2); }
.notes-meta { font-size: 12px; color: #9CA3AF; display: flex; justify-content: space-between; }
.notes-textarea {
  width: 100%; min-height: 120px; max-height: 240px; resize: vertical;
  border-radius: 12px; border: 1px solid rgba(255,255,255,0.14);
  background: rgba(255,255,255,0.05); color: #F9FAFB;
  padding: 12px 14px; font: 400 14px/1.55 var(--font-sans); outline: none;
}
.notes-textarea:focus { border-color: var(--accent); }
.notes-next { font-size: 12px; color: #CBD5E1; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 8px; }
.notes-reset {
  border: 1px solid rgba(255,255,255,0.18); background: transparent; color: #CBD5E1;
  border-radius: 8px; padding: 4px 10px; font-size: 12px; cursor: pointer;
}
/* Overview Grid (G) */
.overview {
  position: fixed; inset: 0; z-index: 80; padding: 48px 36px 90px; overflow-y: auto;
  background: rgba(7, 9, 14, 0.92); backdrop-filter: blur(18px);
  display: none; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; align-content: start;
}
.overview.is-open { display: grid; }
.ov-card {
  text-align: left; cursor: pointer; padding: 18px; border-radius: 16px;
  background: #141926; color: #F7F8FA; border: 1px solid rgba(255,255,255,0.12);
  display: flex; flex-direction: column; gap: 6px; transition: border-color 180ms, transform 180ms;
}
.ov-card:hover, .ov-card.is-current { border-color: var(--accent); transform: translateY(-2px); }
.ov-num { font-family: var(--font-mono); font-size: 12px; color: var(--accent); }
.ov-title { font-size: 16px; font-weight: 700; }
.ov-sub { font-size: 13px; color: #94A3B8; }
@media (max-width: 900px) {
  .cols-2, .cols-3, .cols-4, .split-2, .video-split, .video-gallery.count-2, .video-gallery.count-3 {
    grid-template-columns: 1fr;
  }
  .slide { padding: 54px 18px 88px; justify-content: flex-start; }
  .hud-label { display: none; }
}
@media print {
  body { overflow: visible; }
  .hud, .notes-drawer, .overview, .progress-track, .top-bar { display: none !important; }
  .slide { position: relative; opacity: 1 !important; visibility: visible !important; transform: none !important; page-break-after: always; min-height: 100vh; }
}
"""

JS_TEMPLATE = r"""
(function () {
  var deck = JSON.parse(document.getElementById("deck-data").textContent);
  var slides = Array.from(document.querySelectorAll(".slide"));
  var total = slides.length;
  var idx = 0;
  var notesOpen = false;
  var overviewOpen = false;

  var fill = document.getElementById("progress-fill");
  var counter = document.getElementById("hud-count");
  var topLabel = document.getElementById("top-slide-label");
  var drawer = document.getElementById("notes-drawer");
  var notesBox = document.getElementById("notes-textarea");
  var notesTitle = document.getElementById("notes-slide-title");
  var notesHint = document.getElementById("notes-duration-hint");
  var notesNext = document.getElementById("notes-next");
  var btnNotes = document.getElementById("btn-notes");
  var btnPrev = document.getElementById("btn-prev");
  var btnNext = document.getElementById("btn-next");
  var btnGrid = document.getElementById("btn-grid");
  var btnFs = document.getElementById("btn-fs");
  var btnResetNote = document.getElementById("btn-notes-reset");
  var overview = document.getElementById("overview-grid");

  function storageKey(i) {
    return "agency-pitch-notes:v1:" + (deck.deckId || document.title) + ":slide-" + i;
  }

  function stopAllMedia() {
    document.querySelectorAll("video, audio").forEach(function (m) {
      try { m.pause(); } catch (_) {}
    });
  }

  function syncNotes() {
    var s = deck.slides[idx] || {};
    notesTitle.textContent = "Ghi chú Slide " + (idx + 1) + "/" + total;
    notesHint.textContent = s.durationHint ? ("Thời lượng gợi ý: " + s.durationHint) : "";
    var saved = null;
    try { saved = localStorage.getItem(storageKey(idx)); } catch (_) {}
    notesBox.value = saved !== null ? saved : (s.notes || "");
    var nxt = deck.slides[idx + 1];
    notesNext.textContent = nxt ? ("Tiếp theo: " + (nxt.title || ("Slide " + (idx + 2)))) : "Slide cuối cùng của bộ trình bày";
  }

  function go(nextIdx) {
    if (!total) return;
    var clamped = Math.max(0, Math.min(total - 1, nextIdx));
    if (clamped !== idx) stopAllMedia();
    idx = clamped;

    slides.forEach(function (el, i) {
      el.classList.toggle("is-active", i === idx);
    });
    if (overview) {
      Array.from(overview.children).forEach(function (c, i) {
        c.classList.toggle("is-current", i === idx);
      });
    }

    var pct = total > 1 ? ((idx + 1) / total) * 100 : 100;
    fill.style.width = pct.toFixed(2) + "%";
    counter.textContent = String(idx + 1).padStart(2, "0") + " / " + String(total).padStart(2, "0");
    var cur = deck.slides[idx] || {};
    topLabel.textContent = cur.eyebrow || cur.title || "";
    syncNotes();

    // Autoplay video trên slide hiện tại nếu slide bật data-autoplay
    var activeVideos = slides[idx].querySelectorAll('video[data-autoplay="1"]');
    activeVideos.forEach(function (v) {
      try {
        v.currentTime = 0;
        var p = v.play();
        if (p && p.catch) {
          p.catch(function () {
            v.muted = true;
            v.play().catch(function () {});
          });
        }
      } catch (_) {}
    });
    try { history.replaceState(null, "", "#slide-" + (idx + 1)); } catch (_) {}
  }

  function toggleNotes(force) {
    notesOpen = typeof force === "boolean" ? force : !notesOpen;
    drawer.classList.toggle("is-open", notesOpen);
    drawer.setAttribute("aria-hidden", notesOpen ? "false" : "true");
    btnNotes.classList.toggle("is-on", notesOpen);
  }

  function toggleOverview(force) {
    overviewOpen = typeof force === "boolean" ? force : !overviewOpen;
    overview.classList.toggle("is-open", overviewOpen);
    btnGrid.classList.toggle("is-on", overviewOpen);
  }

  notesBox.addEventListener("input", function () {
    try { localStorage.setItem(storageKey(idx), notesBox.value); } catch (_) {}
  });
  btnResetNote.addEventListener("click", function () {
    try { localStorage.removeItem(storageKey(idx)); } catch (_) {}
    syncNotes();
  });

  btnPrev.addEventListener("click", function () { go(idx - 1); });
  btnNext.addEventListener("click", function () { go(idx + 1); });
  btnNotes.addEventListener("click", function () { toggleNotes(); });
  btnGrid.addEventListener("click", function () { toggleOverview(); });
  btnFs.addEventListener("click", function () {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen && document.documentElement.requestFullscreen();
    } else {
      document.exitFullscreen && document.exitFullscreen();
    }
  });

  if (overview) {
    Array.from(overview.children).forEach(function (btn, i) {
      btn.addEventListener("click", function () {
        go(i);
        toggleOverview(false);
      });
    });
  }

  document.addEventListener("keydown", function (e) {
    var tag = (e.target && e.target.tagName || "").toLowerCase();
    var editing = tag === "textarea" || tag === "input" || (e.target && e.target.isContentEditable);
    if (e.key === "Escape") {
      if (overviewOpen) { toggleOverview(false); return; }
      if (notesOpen) { toggleNotes(false); return; }
    }
    if (editing) return;

    if (e.key === "ArrowRight" || e.key === "ArrowDown" || e.key === "PageDown") {
      e.preventDefault(); go(idx + 1);
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp" || e.key === "PageUp") {
      e.preventDefault(); go(idx - 1);
    } else if (e.code === "Space" || e.key === " ") {
      // Nếu đang focus trực tiếp vào <video> thì để Space điều khiển play/pause video
      if (tag === "video" || tag === "button") return;
      e.preventDefault();
      go(e.shiftKey ? idx - 1 : idx + 1);
    } else if (e.key === "Home") {
      e.preventDefault(); go(0);
    } else if (e.key === "End") {
      e.preventDefault(); go(total - 1);
    } else if (e.key === "s" || e.key === "S") {
      e.preventDefault(); toggleNotes();
    } else if (e.key === "g" || e.key === "G") {
      e.preventDefault(); toggleOverview();
    } else if (e.key === "f" || e.key === "F") {
      e.preventDefault(); btnFs.click();
    }
  });

  // Hỗ trợ vuốt ngang trên màn hình cảm ứng / trackpad
  var touchX = null;
  document.addEventListener("touchstart", function (e) {
    if (e.touches && e.touches.length === 1) touchX = e.touches[0].clientX;
  }, { passive: true });
  document.addEventListener("touchend", function (e) {
    if (touchX === null || !e.changedTouches || !e.changedTouches.length) return;
    var dx = e.changedTouches[0].clientX - touchX;
    touchX = null;
    if (Math.abs(dx) > 54) go(dx < 0 ? idx + 1 : idx - 1);
  }, { passive: true });

  var hashMatch = location.hash.match(/^#slide-(\d+)$/);
  var startSlide = hashMatch ? Math.max(0, Math.min(total - 1, parseInt(hashMatch[1], 10) - 1)) : 0;
  go(startSlide);
})();
"""


def build_deck_html(spec: dict[str, Any], theme_override: str | None = None) -> str:
    theme_key = theme_override or str(spec.get("theme") or "obsidian-gold")
    if theme_key not in THEMES:
        raise SystemExit(f"[!] Theme '{theme_key}' không hợp lệ. Chọn: {', '.join(THEMES)}")
    t = THEMES[theme_key]
    slides = spec.get("slides") or []
    if not slides:
        raise SystemExit("[!] Spec JSON phải có ít nhất 1 phần tử trong mảng 'slides'.")

    title = str(spec.get("title") or "Agency Campaign Pitch Deck")
    agency = str(spec.get("agency") or "FULL STUDIO AGENCY")
    client = str(spec.get("client") or "")
    deck_id = str(spec.get("deckId") or title)

    css = (
        CSS_TEMPLATE.replace("__BG__", t["bg"])
        .replace("__SURFACE__", t["surface"])
        .replace("__SURFACE2__", t["surface2"])
        .replace("__BORDER__", t["border"])
        .replace("__BORDER_SOFT__", t["border_soft"])
        .replace("__TEXT__", t["text"])
        .replace("__MUTED__", t["muted"])
        .replace("__ACCENT__", t["accent"])
        .replace("__ACCENT2__", t["accent2"])
        .replace("__ACCENT_INK__", t["accent_ink"])
        .replace("__GLOW1__", t["glow1"])
        .replace("__GLOW2__", t["glow2"])
    )

    slide_sections = []
    ov_cards = []
    notes_meta = []
    for i, sl in enumerate(slides):
        active_cls = " is-active" if i == 0 else ""
        inner = _render_body(sl, i, spec)
        slide_sections.append(
            f'<section class="slide{active_cls}" data-slide-index="{i}">'
            f'  <div class="slide-inner">{inner}</div>'
            f'</section>'
        )
        ov_cards.append(
            f'<button type="button" class="ov-card">'
            f'  <span class="ov-num">SLIDE {i + 1:02d}</span>'
            f'  <span class="ov-title">{esc(sl.get("title") or f"Slide {i+1}")}</span>'
            f'  <span class="ov-sub">{esc(sl.get("eyebrow") or sl.get("layout") or "")}</span>'
            f'</button>'
        )
        notes_meta.append({
            "title": sl.get("title") or f"Slide {i + 1}",
            "eyebrow": sl.get("eyebrow") or "",
            "notes": sl.get("notes") or "",
            "durationHint": sl.get("durationHint") or "",
        })

    payload = safe_json_for_script({"deckId": deck_id, "slides": notes_meta})
    brand_txt = f"{agency}" + (f" × {client}" if client else "")
    init_pct = f"{(1 / len(slides)) * 100:.2f}%"

    return f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <style>{css}</style>
</head>
<body>
  <div class="ambient" aria-hidden="true"></div>
  <div class="progress-track" role="progressbar" aria-label="Tiến độ trình chiếu">
    <div id="progress-fill" class="progress-fill" style="width: {init_pct}"></div>
  </div>

  <div class="top-bar">
    <div class="brand-mark"><span class="brand-dot"></span><span>{esc(brand_txt)}</span></div>
    <div id="top-slide-label">{esc(slides[0].get("eyebrow") or slides[0].get("title") or "")}</div>
  </div>

  <main class="deck-stage" id="deck-stage">
    {"".join(slide_sections)}
  </main>

  <aside id="notes-drawer" class="notes-drawer" aria-hidden="true">
    <div class="notes-head">
      <strong id="notes-slide-title">Ghi chú Slide 1/{len(slides)}</strong>
      <button type="button" id="btn-notes-reset" class="notes-reset" title="Khôi phục ghi chú gốc">Khôi phục</button>
    </div>
    <div class="notes-meta">
      <span id="notes-duration-hint"></span>
      <span>Phím S để ẩn/hiện</span>
    </div>
    <textarea id="notes-textarea" class="notes-textarea" placeholder="Nhập ghi chú thuyết trình..."></textarea>
    <div id="notes-next" class="notes-next"></div>
  </aside>

  <div id="overview-grid" class="overview" aria-label="Tổng quan tất cả slide">
    {"".join(ov_cards)}
  </div>

  <nav class="hud" aria-label="Điều khiển slide">
    <button type="button" id="btn-prev" class="hud-btn" title="Slide trước (←)">◀ <span class="hud-label">Trước</span></button>
    <span id="hud-count" class="hud-count">01 / {len(slides):02d}</span>
    <button type="button" id="btn-next" class="hud-btn" title="Slide tiếp (→ / Space)"><span class="hud-label">Tiếp</span> ▶</button>
    <span class="hud-sep"></span>
    <button type="button" id="btn-notes" class="hud-btn" title="Speaker Notes (S)">📝 <span class="hud-label">Notes (S)</span></button>
    <button type="button" id="btn-grid" class="hud-btn" title="Tổng quan (G)">⊞ <span class="hud-label">Grid</span></button>
    <button type="button" id="btn-fs" class="hud-btn" title="Toàn màn hình (F)">⛶</button>
  </nav>

  <script type="application/json" id="deck-data">{payload}</script>
  <script>{JS_TEMPLATE}</script>
</body>
</html>
"""


SAMPLE_SPEC: dict[str, Any] = {
    "deckId": "demo-agency-pitch-v7",
    "title": "Đề Xuất Chiến Dịch TVC & Reels Thương Hiệu — Q4",
    "agency": "HT MEDIA × FULL STUDIO",
    "client": "Hằng Thu Pharma",
    "date": "11/2026",
    "theme": "obsidian-gold",
    "slides": [
        {
            "layout": "hero",
            "eyebrow": "ĐỀ XUẤT CHIẾN DỊCH CHUẨN AGENCY V7",
            "title": "Bứt Phá Doanh Số Cuối Năm Với Hệ Sinh Thái Video TVC × Reels",
            "subtitle": "Kết hợp AI Production, Talking-Head chuyên gia và Motion Graphics chuẩn broadcast để tối ưu chuyển đổi đa kênh.",
            "metrics": [
                {"value": "12", "label": "Video Reels 3-Hook"},
                {"value": "02", "label": "Bản TVC Ngang & Dọc"},
                {"value": "3.2x", "label": "Mục tiêu ROAS"},
                {"value": "14 ngày", "label": "Thời gian bàn giao"},
            ],
            "tags": ["TVC 16:9", "Reels 9:16", "Face-Safe", "-14 LUFS"],
            "notes": "Chào khách hàng, nhấn mạnh bộ KPI cam kết trong 14 ngày và điểm khác biệt của hệ sinh thái 2 định dạng Ngang/Dọc.",
            "durationHint": "60 giây",
        },
        {
            "layout": "hooks",
            "eyebrow": "CÔNG THỨC 3-HOOK ĐA GÓC ĐỘ",
            "title": "Ba Mũi Nhọn Thu Hút Khách Hàng Trong 3 Giây Đầu",
            "cards": [
                {
                    "badge": "HOOK 01",
                    "metric": "Nỗi đau",
                    "title": "Đánh Trúng Triệu Chứng Thầm Kín",
                    "desc": "Mở đầu bằng tình huống thực tế khiến người xem dừng lướt ngay lập tức.",
                    "bullets": ["Text Hook vàng-đen vùng an toàn", "Nhịp cắt 0.9s mở màn"],
                },
                {
                    "badge": "HOOK 02",
                    "metric": "Khao khát",
                    "title": "Hình Ảnh Kết Quả & Trải Nghiệm",
                    "desc": "Đặt thành quả thay đổi tích cực lên 3 giây đầu kèm bằng chứng trực quan.",
                    "bullets": ["Cận cảnh sản phẩm 3D sắc nét", "Chuyển cảnh mượt + Micro-SFX"],
                },
                {
                    "badge": "HOOK 03",
                    "metric": "Ngược đám đông",
                    "title": "Phá Vỡ Hiểu Lầm Phổ Biến",
                    "desc": "Chuyên gia/Dược sĩ trực tiếp phản biện sai lầm để tạo uy tín chuyên môn.",
                    "bullets": ["Thẻ tên Lower-Third chuẩn", "Phụ đề nhấn từ khóa rõ nét"],
                },
            ],
            "notes": "Giải thích lý do mỗi chủ đề đều quay 3 biến thể Hook để chạy A/B test giảm CPM trên Meta & TikTok.",
            "durationHint": "90 giây",
        },
        {
            "layout": "video",
            "eyebrow": "SẢN PHẨM MINH HỌA THỰC TẾ",
            "title": "Demo Bản Dựng Dọc 9:16 & Tiêu Chuẩn Nghiệm Thu",
            "video": {
                "src": "assets/demo_reels_9x16.mp4",
                "aspect": "9:16",
                "caption": "Bản dựng thử nghiệm Reels 9:16 — tự động dừng tiếng khi sang slide khác",
            },
            "bullets": [
                {"label": "Khung hình", "text": "1080×1920 @ 30fps, kiểm vùng đen an toàn TikTok × Reels."},
                {"label": "Âm thanh", "text": "Voice -14.0 LUFS, Sidechain Ducking mượt, không nhiễu cắt."},
                {"label": "Nhận diện", "text": "Khóa cứng ảnh sản phẩm thật, chữ Gradient 5 điểm dừng."},
            ],
            "tags": ["1080×1920", "Safe-Zone Checked", "Micro-SFX"],
            "callout": "Bấm Play trực tiếp trên slide để kiểm tra nhịp cắt và âm lượng giọng đọc.",
            "notes": "Mở video mẫu cho khách xem 15 giây đầu, chỉ rõ vùng an toàn không bị nút Like/Comment che chữ.",
            "durationHint": "90 giây",
        },
        {
            "layout": "table",
            "eyebrow": "MEDIA PLAN & BÀN GIAO",
            "title": "Bảng Phân Bổ Sản Xuất & Hạng Mục Bàn Giao",
            "table": {
                "headers": ["Hạng mục", "Định dạng", "Số lượng", "Thời gian", "Tiêu chuẩn QC"],
                "rows": [
                    ["TVC Thương Hiệu Chủ Đạo", "16:9 & 9:16", "02 bản", "Tuần 1", "24fps · Color LUT + Mix Broadcast"],
                    ["Series Talking-Head Chuyên Gia", "9:16 Reels", "08 video", "Tuần 1–2", "Face-Safe · Không lặp thoại"],
                    ["Reels Bán Hàng Chuyển Đổi", "9:16 Ads", "04 video", "Tuần 2", "-11 LUFS · Bento B-Roll"],
                ],
            },
            "callout": "Mỗi video hoàn thiện kèm báo cáo kiểm định QC tự động và lưu đồng bộ cả bản Ngang lẫn Dọc.",
            "notes": "Chốt lại tiến độ bàn giao theo từng tuần và quy trình duyệt bản nháp 1 vòng trước khi xuất Final.",
            "durationHint": "60 giây",
        },
        {
            "layout": "cta",
            "eyebrow": "BƯỚC TIẾP THEO",
            "title": "Sẵn Sàng Khởi Động Tuần Sản Xuất Đầu Tiên",
            "bullets": [
                "Chốt bộ 3-Hook trọng tâm và danh sách SKU sản phẩm khóa nhận diện.",
                "Bàn giao toàn bộ tư liệu gốc & thống nhất ngày quay/thu giọng mẫu.",
                "Phát hành đợt video đầu tiên sau 5 ngày làm việc kể từ khi duyệt kịch bản.",
            ],
            "tags": ["Duyệt Spec", "Khởi Động Sản Xuất", "Bảo Hành Chỉnh Sửa 1 Vòng"],
            "contact": {"Đơn vị": "HT Media × Full Studio", "Ghi chú": "Nhấn phím S để xem/sửa ghi chú"},
            "notes": "Hỏi khách hàng xác nhận gói triển khai và lịch họp chốt kịch bản chi tiết.",
            "durationHint": "45 giây",
        },
    ],
}


def self_test() -> int:
    errors: list[str] = []

    def check(cond: bool, msg: str) -> None:
        print(("  ✔ " if cond else "  ✘ ") + msg)
        if not cond:
            errors.append(msg)

    print("[self-test] agency_pitch_deck_builder.py")
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        spec = json.loads(json.dumps(SAMPLE_SPEC))
        spec["slides"].append({
            "layout": "content",
            "title": "XSS Check <script>alert(1)</script>",
            "notes": "Kiểm tra dấu tiếng Việt: Đắk Lắk — 100% an toàn </script>",
            "bullets": ["Mục A & B"],
        })
        spec_path = td / "pitch.json"
        out_path = td / "pitch_deck.html"
        spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

        rc = main(["--spec-json", str(spec_path), "--out-html", str(out_path)])
        check(rc == 0 and out_path.is_file(), "CLI xuất file HTML thành công")
        doc = out_path.read_text(encoding="utf-8")

        check("<!doctype html>" in doc.lower(), "cấu trúc HTML5 hợp lệ")
        check("<video id=" in doc and "controls" in doc, "nhúng thẻ <video controls>")
        check("is-vertical" in doc, "hỗ trợ khung dọc 9:16 cho video Reels")
        check('id="notes-drawer"' in doc and "ArrowRight" in doc and 'e.code === "Space"' in doc,
              "có điều hướng Mũi tên/Space và ngăn kéo Speaker Notes")
        check('e.key === "s" || e.key === "S"' in doc, "gắn phím tắt S mở Speaker Notes")
        check('id="progress-fill"' in doc and "cubic-bezier" in doc, "có thanh tiến trình mượt")
        check("stopAllMedia" in doc and "m.pause()" in doc, "tự động dừng video khi chuyển slide")
        check("XSS Check &lt;script&gt;alert(1)&lt;/script&gt;" in doc, "escape XSS trong tiêu đề")
        check("alert(1)</script>" not in doc, "không lọt thẻ <script> thô")
        check("Đắk Lắk" in doc and "Bứt Phá Doanh Số" in doc, "bảo toàn đầy đủ tiếng Việt UTF-8")

        for th in THEMES:
            html_th = build_deck_html(SAMPLE_SPEC, theme_override=th)
            if len(html_th) < 5000:
                errors.append(f"theme {th} quá ngắn")
        check(not any("theme" in e for e in errors), f"render đủ {len(THEMES)} theme sang trọng")

    if errors:
        print(f"SELF_TEST_FAIL ({len(errors)} lỗi)")
        return 1
    print("SELF_TEST_OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Xuất bộ Slide HTML thuyết trình chiến dịch khách hàng sang trọng (offline 100%).")
    ap.add_argument("--spec-json", "-i", help="Đường dẫn file JSON kịch bản Pitch Deck")
    ap.add_argument("--out-html", "-o", help="Đường dẫn file HTML xuất ra")
    ap.add_argument("--theme", choices=list(THEMES), help="Ghi đè theme (mặc định lấy từ spec hoặc obsidian-gold)")
    ap.add_argument("--write-sample-spec", help="Ghi file JSON mẫu chuẩn để chỉnh sửa nhanh")
    ap.add_argument("--self-test", action="store_true", help="Chạy kiểm thử nội bộ, in SELF_TEST_OK")
    a = ap.parse_args(argv)

    if a.self_test:
        return self_test()

    if a.write_sample_spec:
        p = Path(a.write_sample_spec)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(SAMPLE_SPEC, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OK] Đã ghi file mẫu -> {p}")
        return 0

    if not a.spec_json:
        ap.print_help()
        return 1

    spec_path = Path(a.spec_json)
    if not spec_path.is_file():
        print(f"[!] Không tìm thấy file spec JSON: {spec_path}", file=sys.stderr)
        return 2

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    out_path = Path(a.out_html) if a.out_html else spec_path.with_suffix(".html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = build_deck_html(spec, theme_override=a.theme)
    out_path.write_text(rendered, encoding="utf-8")
    print(f"[OK] Đã xuất {len(spec.get('slides', []))} slides -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
