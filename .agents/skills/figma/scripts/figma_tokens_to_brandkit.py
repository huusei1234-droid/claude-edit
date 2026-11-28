# -*- coding: utf-8 -*-
"""
figma_tokens_to_brandkit.py — V7 (Figma Design Tokens -> Brand Kit Converter)

Chuyển đổi Figma Design Tokens JSON (hỗ trợ W3C DTCG `$value`/`$type`, Tokens Studio `value`/`type`,
Figma REST Variables API `{r,g,b,a}`, hoặc JSON biến CSS/palette phẳng; tự giải quyết tham chiếu
`{group.token}`) sang bộ Brand Kit chuẩn Full Studio / HyperFrames:

  1. `brand_guidelines.json`  — Hồ sơ thương hiệu chuẩn Studio (palette, typography, tokens,
                                5-stop Silk & Gold gradients, WCAG 2.1 contrast audit & warnings).
  2. `brand-tokens.css`       — Biến CSS `:root` + lớp chữ 2 tầng Zero-Stroke-Loss
                                (`.grad-wrap`, `.grad-back`, `.grad-front`, `.grad-brand-silk`,
                                `.grad-brand-gold`) với dải `5-stop Silk/Gold Gradient` + quét sáng.

Ví dụ:
  python -X utf8 figma_tokens_to_brandkit.py --tokens-json figma-tokens.json \
      --brand-name "Hằng Thu Pharma (HTPM)" --out-dir ./brand_kit
  python -X utf8 figma_tokens_to_brandkit.py --self-test
"""
from __future__ import annotations

import argparse
import colorsys
import contextlib
import datetime as _dt
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from typing import Any

SCHEMA = "figma-brandkit/v7"
GOLD_REFERENCE_STOPS = [
    {"pos": 0, "hex": "#FFFDF2"},
    {"pos": 25, "hex": "#FCE181"},
    {"pos": 52, "hex": "#D69228"},
    {"pos": 76, "hex": "#FFEBA8"},
    {"pos": 100, "hex": "#9A5E0C"},
]
SHEEN_OVERLAY = (
    "linear-gradient(115deg, rgba(255,255,255,0) 34%, "
    "rgba(255,255,255,0.94) 50%, rgba(255,255,255,0) 66%)"
)
DEFAULT_FONTS = {
    "headline": "Fraunces-Black",
    "subhead": "BeVietnamPro-SemiBold",
    "body": "BeVietnamPro-Regular",
    "script": "DancingScript-Bold",
}

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # pragma: no cover
        pass


# --------------------------------------------------------------------------- color & WCAG math
def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    elif len(h) == 8:
        h = h[:6]
    if len(h) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise ValueError(f"Mã màu hex không hợp lệ: {hex_str!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def parse_color(val: Any) -> tuple[str, float] | None:
    """Chuẩn hoá nhiều dạng màu Figma/DTCG/CSS về (#RRGGBB, alpha 0..1)."""
    if isinstance(val, str):
        s = val.strip()
        if re.fullmatch(r"#?[0-9a-fA-F]{3}", s):
            h = s.lstrip("#")
            return "#" + "".join(c * 2 for c in h).upper(), 1.0
        if re.fullmatch(r"#?[0-9a-fA-F]{6}", s):
            return "#" + s.lstrip("#").upper(), 1.0
        if re.fullmatch(r"#?[0-9a-fA-F]{8}", s):
            h = s.lstrip("#").upper()
            return "#" + h[:6], round(int(h[6:8], 16) / 255.0, 3)
        m = re.fullmatch(
            r"rgba?\(\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})"
            r"(?:\s*[,/]\s*([0-9.]+%?))?\s*\)",
            s,
            flags=re.I,
        )
        if m:
            r, g, b = (min(255, int(m.group(i))) for i in (1, 2, 3))
            a_raw = m.group(4)
            alpha = 1.0
            if a_raw:
                alpha = float(a_raw[:-1]) / 100.0 if a_raw.endswith("%") else float(a_raw)
            return rgb_to_hex(r, g, b), round(_clamp(alpha), 3)
        return None

    if isinstance(val, dict):
        # Figma Variables API {r, g, b, a} (0..1) hoặc 0..255
        if all(k in val for k in ("r", "g", "b")) and all(isinstance(val[k], (int, float)) for k in ("r", "g", "b")):
            r, g, b = float(val["r"]), float(val["g"]), float(val["b"])
            scale = 1.0 if max(r, g, b) <= 1.0 else 1.0 / 255.0
            a = float(val.get("a", val.get("alpha", 1.0)))
            return rgb_to_hex(round(r * scale * 255), round(g * scale * 255), round(b * scale * 255)), round(_clamp(a), 3)
        # W3C DTCG color object {"colorSpace": "srgb", "components": [r, g, b], "alpha": 1}
        comps = val.get("components")
        if isinstance(comps, list) and len(comps) >= 3 and all(isinstance(x, (int, float)) for x in comps[:3]):
            r, g, b = (_clamp(float(comps[i])) for i in range(3))
            a = float(val.get("alpha", 1.0))
            return rgb_to_hex(round(r * 255), round(g * 255), round(b * 255)), round(_clamp(a), 3)
        if "hex" in val and isinstance(val["hex"], str):
            return parse_color(val["hex"])
    return None


def relative_luminance(hex_str: str) -> float:
    """Độ sáng tương đối theo chuẩn WCAG 2.1."""
    def lin(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(hex_str)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Tỷ lệ tương phản WCAG 2.1 trong khoảng [1.0, 21.0]."""
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _hsl_hex(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h % 1.0, _clamp(l), _clamp(s))
    return rgb_to_hex(round(r * 255), round(g * 255), round(b * 255))


def compute_5stop_silk_gradient(primary_hex: str) -> dict[str, Any]:
    """
    Tính dải 5-stop Silk Satin Gradient từ màu chủ đạo của thương hiệu.
    Theo đường cong ánh lụa chuẩn studio (`94% -> 69% -> core -> 81% -> 26%` lightness).
    """
    r, g, b = hex_to_rgb(primary_hex)
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    # Giữ độ bão hoà cho sắc lụa ngay cả khi brand gốc gần xám/tối
    sat_core = max(s, 0.35) if s > 0.06 else 0.14
    core_l = _clamp(l, 0.30, 0.56)
    stops = [
        {"pos": 0, "hex": _hsl_hex(h, min(1.0, sat_core * 0.92 + 0.08), 0.94)},
        {"pos": 24, "hex": _hsl_hex(h, min(1.0, sat_core * 0.98 + 0.06), _clamp(core_l + 0.24, 0.62, 0.76))},
        {"pos": 52, "hex": primary_hex.upper() if 0.28 <= l <= 0.58 else _hsl_hex(h, sat_core, core_l)},
        {"pos": 76, "hex": _hsl_hex(h, min(1.0, sat_core * 0.95 + 0.05), _clamp(core_l + 0.34, 0.74, 0.85))},
        {"pos": 100, "hex": _hsl_hex(h, min(1.0, sat_core * 0.95), _clamp(core_l * 0.52, 0.16, 0.30))},
    ]
    grad_css = "linear-gradient(180deg, " + ", ".join(f"{st['hex']} {st['pos']}%" for st in stops) + ")"
    return {"name": "brand-silk-5stop", "source_hex": primary_hex.upper(), "stops": stops, "css": grad_css}


def compute_5stop_gold_gradient(gold_hex: str | None = None) -> dict[str, Any]:
    """
    Tính dải 5-stop Gold Gradient ánh kim.
    Nếu có token màu vàng/gold trong Figma sẽ neo sắc vàng thật theo hue 30°..50°,
    ngược lại dùng dải Champagne Gold chuẩn studio.
    """
    if not gold_hex:
        stops = [dict(st) for st in GOLD_REFERENCE_STOPS]
        src = stops[2]["hex"]
    else:
        r, g, b = hex_to_rgb(gold_hex)
        h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        # Ép sắc về vùng vàng kim ấm [28°..48°] nếu token đầu vào hợp lý, tránh lệch sang xanh/đỏ
        deg = h * 360.0
        if 20.0 <= deg <= 60.0 and s >= 0.25:
            gold_h = h
            gold_s = _clamp(max(s, 0.65), 0.62, 0.92)
            core_l = _clamp(l, 0.40, 0.56)
            stops = [
                {"pos": 0, "hex": _hsl_hex(min(0.14, gold_h + 0.025), 0.92, 0.96)},
                {"pos": 25, "hex": _hsl_hex(min(0.13, gold_h + 0.015), min(0.95, gold_s + 0.08), 0.75)},
                {"pos": 52, "hex": gold_hex.upper() if 0.38 <= l <= 0.58 else _hsl_hex(gold_h, gold_s, core_l)},
                {"pos": 76, "hex": _hsl_hex(min(0.13, gold_h + 0.018), 0.96, 0.83)},
                {"pos": 100, "hex": _hsl_hex(max(0.08, gold_h - 0.008), min(0.92, gold_s + 0.05), 0.31)},
            ]
            src = gold_hex.upper()
        else:
            stops = [dict(st) for st in GOLD_REFERENCE_STOPS]
            src = gold_hex.upper()
    grad_css = "linear-gradient(180deg, " + ", ".join(f"{st['hex']} {st['pos']}%" for st in stops) + ")"
    return {"name": "brand-gold-5stop", "source_hex": src, "stops": stops, "css": grad_css}


# --------------------------------------------------------------------------- token ingestion
def _slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    ascii_only = "".join(ch for ch in norm if not unicodedata.combining(ch))
    s = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_only.lower()).strip("-")
    return s or "brand-kit"


def _css_var_name(path: str) -> str:
    clean = _slugify(path)
    return f"--fig-{clean}" if not clean.startswith("fig-") else f"--{clean}"


def _extract_raw_tokens(data: Any) -> dict[str, dict[str, Any]]:
    """
    Trích xuất phẳng toàn bộ token từ nhiều cấu trúc JSON Figma phổ biến:
      - Figma REST Variables API (`meta.variables` hoặc `variables` dạng dict/list)
      - W3C DTCG (`$value` / `$type`) & Tokens Studio (`value` / `type`)
      - Flat CSS map hoặc nested dict (`{"colors": {"primary": "#C91860"}}`)
    """
    flat: dict[str, dict[str, Any]] = {}

    # 1) Figma REST Variables API (dict hoặc list)
    vars_src = None
    if isinstance(data, dict):
        if isinstance(data.get("meta"), dict) and isinstance(data["meta"].get("variables"), (dict, list)):
            vars_src = data["meta"]["variables"]
        elif isinstance(data.get("variables"), (dict, list)):
            vars_src = data["variables"]
    var_items = vars_src.values() if isinstance(vars_src, dict) else (vars_src if isinstance(vars_src, list) else [])
    for v in var_items:
        if not isinstance(v, dict):
            continue
        name = str(v.get("name", "")).replace("/", ".")
        vtype = str(v.get("resolvedType", v.get("type", ""))).lower()
        vbm = v.get("valuesByMode")
        val = v.get("value")
        if val is None and isinstance(vbm, dict) and vbm:
            val = next(iter(vbm.values()))
        if name and val is not None:
            flat[name] = {"value": val, "type": vtype, "description": v.get("description", "")}

    # 2) W3C DTCG / Tokens Studio / nested dict
    skip_keys = {"meta", "variables", "$extensions", "$metadata", "$themes"}

    def walk(node: Any, prefix: str, inherited_type: str = "") -> None:
        if not isinstance(node, dict):
            return
        cur_type = str(node.get("$type", node.get("type", inherited_type))).lower()
        # Leaf token có $value hoặc value
        if "$value" in node or "value" in node:
            val = node.get("$value", node.get("value"))
            if prefix:
                flat[prefix] = {
                    "value": val,
                    "type": cur_type,
                    "description": str(node.get("$description", node.get("description", ""))),
                }
            return
        for k, v in node.items():
            if k.startswith("$") or (not prefix and k in skip_keys and vars_src is not None):
                continue
            key_path = f"{prefix}.{k}".lstrip(".") if not k.startswith("--") else k.lstrip("-")
            if isinstance(v, dict):
                # Kiểm tra nếu v chính là object màu {r,g,b} hoặc {components: [...]}
                if parse_color(v) is not None and "$value" not in v and "value" not in v:
                    flat[key_path] = {"value": v, "type": cur_type or "color", "description": ""}
                else:
                    walk(v, key_path, cur_type)
            elif isinstance(v, (str, int, float)):
                flat[key_path] = {"value": v, "type": cur_type, "description": ""}

    if isinstance(data, dict):
        walk(data, "")
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and "name" in item and ("value" in item or "$value" in item):
                n = str(item["name"]).replace("/", ".").lstrip("-")
                flat[n] = {
                    "value": item.get("$value", item.get("value")),
                    "type": str(item.get("$type", item.get("type", ""))).lower(),
                    "description": str(item.get("description", "")),
                }
    return flat


def _resolve_references(flat: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Giải quyết tham chiếu kiểu `{color.brand.primary}` hoặc `var(--...)` tối đa 8 tầng."""
    lookup = {k.lower(): v["value"] for k, v in flat.items()}

    def resolve_val(val: Any, depth: int = 0) -> Any:
        if depth > 8:
            return val
        if isinstance(val, str):
            m = re.fullmatch(r"\{\s*([^}]+)\s*\}", val.strip())
            if m:
                ref_key = m.group(1).replace("/", ".").lower()
                if ref_key in lookup:
                    return resolve_val(lookup[ref_key], depth + 1)
        elif isinstance(val, dict):
            return {k: resolve_val(v, depth + 1) for k, v in val.items()}
        return val

    return {k: {**meta, "value": resolve_val(meta["value"])} for k, meta in flat.items()}


# --------------------------------------------------------------------------- classification & audit
def _fold_key(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).replace("đ", "d").replace("Đ", "D")


def _match_token(colors: dict[str, str], patterns: tuple[str, ...]) -> str | None:
    for pat in patterns:
        rx = re.compile(pat, flags=re.I)
        for name, hx in colors.items():
            if rx.search(name) or rx.search(_fold_key(name)):
                return hx
    return None


def _classify_colors(colors: dict[str, str]) -> dict[str, str]:
    primary = _match_token(colors, (r"\bprimary\b", r"\bbrand[-_.]?(main|1)?\b", r"\bchinh\b", r"\baccent[-_.]?1\b"))
    secondary = _match_token(colors, (r"\bsecondary\b", r"\bsoft\b", r"\btint\b", r"\bphu\b", r"\baccent[-_.]?2\b"))
    accent_gold = _match_token(colors, (r"\bgold\b", r"\bchampagne\b", r"\bvang\b", r"\bbling\b", r"\baccent\b"))
    background = _match_token(
        colors,
        (r"\b(bg|background|surface|canvas|nen)\b", r"\bcream\b", r"\bpaper\b", r"\bbase\b"),
    )
    text_primary = _match_token(
        colors,
        (r"\b(text[-_.]?(primary|main|default|body)?|foreground|fg|ink|heading|chu)\b",),
    )
    text_on_primary = _match_token(
        colors,
        (r"\b(on[-_.]?primary|text[-_.]?(inverse|on[-_.]?brand|on[-_.]?primary)|inverse)\b",),
    )

    ordered = list(colors.values())
    if not primary:
        primary = ordered[0] if ordered else "#C91860"
    if not background:
        background = "#FFFFFF"
    if not text_primary:
        text_primary = "#111827" if relative_luminance(background) > 0.35 else "#F9FAFB"
    if not secondary:
        # Tạo tông phụ nhạt nếu thiếu
        r, g, b = hex_to_rgb(primary)
        h, _, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        secondary = _hsl_hex(h, min(1.0, max(s, 0.45)), 0.90)
    if not text_on_primary:
        text_on_primary = "#FFFFFF" if contrast_ratio("#FFFFFF", primary) >= contrast_ratio("#111827", primary) else "#111827"

    palette = {
        "primary": primary,
        "secondary": secondary,
        "accent_gold": accent_gold or "#F6CF65",
        "background": background,
        "text_primary": text_primary,
        "text_on_primary": text_on_primary,
    }
    return palette


def _extract_fonts(flat: dict[str, dict[str, Any]]) -> dict[str, str]:
    fonts = dict(DEFAULT_FONTS)
    font_candidates: dict[str, str] = {}
    for name, meta in flat.items():
        t = meta.get("type", "")
        val = meta.get("value")
        if t in ("fontfamily", "fontfamilies", "typography") or re.search(r"font|type|heading|body|script", name, re.I):
            if isinstance(val, dict) and "fontFamily" in val and isinstance(val["fontFamily"], str):
                font_candidates[name] = val["fontFamily"]
            elif isinstance(val, str) and not val.startswith("#") and not parse_color(val):
                font_candidates[name] = val.strip().strip("'\"")

    for role, rx in (
        ("headline", r"headline|display|heading|title|h1|tieu[-_.]?de"),
        ("subhead", r"subhead|subtitle|h2|h3|ui"),
        ("body", r"\bbody\b|paragraph|text|caption|copy"),
        ("script", r"script|signature|hand|serif[-_.]?italic|chu[-_.]?ky"),
    ):
        for k, v in font_candidates.items():
            if re.search(rx, k, re.I) and v:
                fonts[role] = v
                break
    return fonts


def audit_contrast(
    palette: dict[str, str],
    silk_grad: dict[str, Any],
    gold_grad: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[str], str]:
    """Kiểm tra tương phản WCAG 2.1 cho các cặp màu & dải 5-stop Silk/Gold Gradient."""
    bg = palette["background"]
    pairs = [
        ("text_primary on background", palette["text_primary"], bg, 4.5, 3.0),
        ("text_primary on secondary (badge/pill)", palette["text_primary"], palette["secondary"], 4.5, 3.0),
        ("primary on background (large/headline)", palette["primary"], bg, 4.5, 3.0),
        ("text_on_primary on primary", palette["text_on_primary"], palette["primary"], 4.5, 3.0),
        ("secondary on background", palette["secondary"], bg, 4.5, 3.0),
        ("accent_gold on background", palette["accent_gold"], bg, 4.5, 3.0),
    ]
    audit: list[dict[str, Any]] = []
    warnings: list[str] = []

    for label, fg, bg_c, aa_normal, aa_large in pairs:
        ratio = contrast_ratio(fg, bg_c)
        if ratio >= 7.0:
            level = "AAA"
        elif ratio >= aa_normal:
            level = "AA"
        elif ratio >= aa_large:
            level = "AA-Large"
        else:
            level = "FAIL"
        item = {"pair": label, "fg": fg, "bg": bg_c, "ratio": ratio, "wcag_level": level}
        audit.append(item)
        if level == "FAIL":
            warnings.append(
                f"Độ tương phản thấp ({ratio}:1 < 3.0:1) ở cặp '{label}' ({fg} trên {bg_c}) — "
                "cần đổi màu chữ/nền hoặc thêm viền tách nền (.grad-back)."
            )
        elif level == "AA-Large" and "text_primary" in label:
            warnings.append(
                f"Cặp chữ chính '{label}' chỉ đạt AA-Large ({ratio}:1 < 4.5:1) — chỉ dùng cho chữ lớn >= 18pt đậm."
            )

    # Kiểm tra dải 5-stop Silk & Gold trên nền thương hiệu
    for gname, grad in (("5-stop Silk Gradient", silk_grad), ("5-stop Gold Gradient", gold_grad)):
        ratios = [contrast_ratio(st["hex"], bg) for st in grad["stops"]]
        min_r = min(ratios)
        core_r = ratios[2]  # stop 52%
        audit.append({
            "pair": f"{gname} on background",
            "fg": grad["stops"][2]["hex"],
            "bg": bg,
            "min_stop_ratio": min_r,
            "core_stop_ratio": core_r,
            "wcag_level": "AA" if min_r >= 4.5 else ("AA-Large (needs stroke)" if core_r >= 3.0 else "FAIL (needs stroke/backing)"),
        })
        if min_r < 3.0:
            warnings.append(
                f"{gname} có điểm dừng sáng/tối đạt tương phản min {min_r}:1 (< 3.0:1) trên nền {bg} — "
                "BẮT BUỘC dùng lớp đế tách viền `.grad-back` (Zero-Stroke-Loss) hoặc đặt lên thẻ nền tương phản."
            )

    # Chọn màu viền tách nền tối ưu cho .grad-back
    bg_lum = relative_luminance(bg)
    recommended_stroke = "#180A14" if bg_lum > 0.45 else "#FFFFFF"
    return audit, warnings, recommended_stroke


# --------------------------------------------------------------------------- builders
def build_brandkit(tokens_data: Any, brand_name: str, industry: str = "", lut: str = "", voice: str = "") -> tuple[dict[str, Any], str]:
    raw = _extract_raw_tokens(tokens_data)
    resolved = _resolve_references(raw)

    colors: dict[str, str] = {}
    dimensions: dict[str, str] = {}
    other_tokens: dict[str, Any] = {}

    for key, meta in resolved.items():
        val = meta["value"]
        parsed = parse_color(val)
        if parsed is not None:
            colors[key] = parsed[0]
        elif isinstance(val, (int, float)) or (isinstance(val, str) and re.fullmatch(r"-?[\d.]+\s*(px|rem|em|%)?", val.strip())):
            dimensions[key] = str(val)
        else:
            other_tokens[key] = val

    palette = _classify_colors(colors)
    fonts = _extract_fonts(resolved)
    silk_grad = compute_5stop_silk_gradient(palette["primary"])
    gold_hex_src = _match_token(colors, (r"\bgold\b", r"\bchampagne\b", r"\bvang\b"))
    gold_grad = compute_5stop_gold_gradient(gold_hex_src)
    audit, warnings, rec_stroke = audit_contrast(palette, silk_grad, gold_grad)

    slug = _slugify(brand_name)
    guidelines = {
        "schema": SCHEMA,
        "generated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "folder": slug,
        "brand_name": brand_name,
        "industry": industry or "Chưa khai báo (Figma Import)",
        "palette": {
            **palette,
            "extra_tokens": {k: v for k, v in colors.items() if v not in palette.values()},
        },
        "gradient_presets": {
            "silk_5stop": silk_grad,
            "gold_5stop": gold_grad,
            "recommended_stroke_color": rec_stroke,
            "sheen_overlay": SHEEN_OVERLAY,
        },
        "recommended_fonts": fonts,
        "tokens": {
            "colors": colors,
            "dimensions": dimensions,
            "other": other_tokens,
        },
        "contrast_audit": audit,
        "warnings": warnings,
    }
    if lut:
        guidelines["recommended_lut"] = lut
    if voice:
        guidelines["voice_profile"] = voice

    css = render_css(brand_name, guidelines)
    return guidelines, css


def render_css(brand_name: str, g: dict[str, Any]) -> str:
    pal = g["palette"]
    silk = g["gradient_presets"]["silk_5stop"]
    gold = g["gradient_presets"]["gold_5stop"]
    stroke = g["gradient_presets"]["recommended_stroke_color"]
    fonts = g["recommended_fonts"]
    lines = [
        "/* ============================================================================",
        f" * BRAND DESIGN TOKENS & 5-STOP SILK/GOLD GRADIENTS — {brand_name}",
        f" * Generated by figma_tokens_to_brandkit.py ({SCHEMA})",
        " * Zero-Stroke-Loss: tách lớp đế viền (.grad-back) & lớp ruột gradient (.grad-front)",
        " * ============================================================================ */",
        "",
    ]
    if g["warnings"]:
        lines.append("/* [CẢNH BÁO TƯƠNG PHẢN CHỮ - WCAG 2.1]")
        for w in g["warnings"]:
            lines.append(f" *  - {w}")
        lines.append(" */")
        lines.append("")

    lines.append(":root {")
    lines.append(f"  --brand-primary: {pal['primary']};")
    lines.append(f"  --brand-secondary: {pal['secondary']};")
    lines.append(f"  --brand-accent-gold: {pal['accent_gold']};")
    lines.append(f"  --brand-bg: {pal['background']};")
    lines.append(f"  --brand-text: {pal['text_primary']};")
    lines.append(f"  --brand-on-primary: {pal['text_on_primary']};")
    lines.append(f"  --brand-stroke-safe: {stroke};")
    lines.append(f"  --font-headline: '{fonts['headline']}', sans-serif;")
    lines.append(f"  --font-subhead: '{fonts['subhead']}', sans-serif;")
    lines.append(f"  --font-body: '{fonts['body']}', sans-serif;")
    lines.append(f"  --font-script: '{fonts['script']}', cursive;")
    lines.append("")
    lines.append("  /* 5-Stop Silk Gradient (tính từ --brand-primary) */")
    for idx, st in enumerate(silk["stops"], 1):
        lines.append(f"  --grad-silk-stop-{idx}: {st['hex']};")
    lines.append(f"  --grad-silk-5stop: {silk['css']};")
    lines.append("")
    lines.append("  /* 5-Stop Gold Gradient */")
    for idx, st in enumerate(gold["stops"], 1):
        lines.append(f"  --grad-gold-stop-{idx}: {st['hex']};")
    lines.append(f"  --grad-gold-5stop: {gold['css']};")
    lines.append("")
    lines.append("  /* Raw Figma Tokens */")
    for k, hx in g["tokens"]["colors"].items():
        lines.append(f"  {_css_var_name(k)}: {hx};")
    for k, dim in g["tokens"]["dimensions"].items():
        lines.append(f"  {_css_var_name(k)}: {dim};")
    lines.append("}")
    lines.extend([
        "",
        ".grad-wrap {",
        "  position: relative;",
        "  display: inline-block;",
        "}",
        "",
        ".grad-back {",
        "  display: block;",
        "  user-select: none;",
        "  paint-order: stroke fill;",
        "  -webkit-text-stroke: 12px var(--brand-stroke-safe);",
        "  color: var(--brand-stroke-safe);",
        "  filter: drop-shadow(0 6px 14px rgba(24, 8, 20, 0.36));",
        "}",
        "",
        ".grad-front {",
        "  position: absolute;",
        "  inset: 0;",
        "  display: block;",
        "  -webkit-background-clip: text;",
        "  background-clip: text;",
        "  color: transparent;",
        "  background-size: 240% 100%, 100% 100%;",
        "  background-position: -130% 0, 0 0;",
        "}",
        "",
        ".grad-brand-silk {",
        f"  background-image: {SHEEN_OVERLAY}, var(--grad-silk-5stop);",
        "}",
        "",
        ".grad-brand-gold {",
        f"  background-image: {SHEEN_OVERLAY}, var(--grad-gold-5stop);",
        "}",
        "",
    ])
    return "\n".join(lines)


# --------------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="figma_tokens_to_brandkit",
        description="V7 — Chuyển đổi Figma Design Tokens sang brand_guidelines.json + brand-tokens.css.",
    )
    ap.add_argument("--tokens-json", help="Đường dẫn file Figma Design Tokens JSON")
    ap.add_argument("--brand-name", help="Tên thương hiệu (vd: 'Hằng Thu Pharma (HTPM)')")
    ap.add_argument("--out-dir", help="Thư mục xuất brand_guidelines.json và brand-tokens.css")
    ap.add_argument("--industry", default="", help="Ngành hàng (tuỳ chọn)")
    ap.add_argument("--lut", default="", help="Tên file LUT khuyến nghị (tuỳ chọn)")
    ap.add_argument("--voice", default="", help="Hồ sơ giọng đọc khuyến nghị (tuỳ chọn)")
    ap.add_argument("--self-test", action="store_true", help="Chạy kiểm thử nội bộ và in SELF_TEST_OK")
    return ap


def run(argv: list[str] | None = None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.tokens_json or not a.out_dir:
        ap.error("cần --tokens-json và --out-dir (hoặc chạy --self-test)")
    with open(a.tokens_json, "r", encoding="utf-8") as f:
        data = json.load(f)
    brand_name = a.brand_name or os.path.splitext(os.path.basename(a.tokens_json))[0]
    guidelines, css = build_brandkit(data, brand_name, industry=a.industry, lut=a.lut, voice=a.voice)

    out_dir = os.path.abspath(os.path.expanduser(a.out_dir))
    os.makedirs(out_dir, exist_ok=True)
    json_path = os.path.join(out_dir, "brand_guidelines.json")
    css_path = os.path.join(out_dir, "brand-tokens.css")
    with open(json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(guidelines, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(css_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(css)

    print(f"[figma-v7] {brand_name} -> {json_path}")
    print(f"[figma-v7] CSS tokens + 5-stop Silk/Gold -> {css_path}")
    for w in guidelines["warnings"]:
        print(f"[figma-v7][WARN] {w}")
    return 0


# --------------------------------------------------------------------------- self-test
def self_test() -> int:
    tmp = tempfile.mkdtemp(prefix="figma_v7_selftest_")
    try:
        checks = 0
        # 1) DTCG + Tokens Studio có tham chiếu {alias} + typography
        dtcg_tokens = {
            "color": {
                "brand": {
                    "primary": {"$value": "#C91860", "$type": "color"},
                    "secondary": {"$value": "#FFD6E5", "$type": "color"},
                    "gold": {"$value": "#E8BA54", "$type": "color"},
                },
                "surface": {"background": {"$value": "#FFFDF9", "$type": "color"}},
                "text": {
                    "primary": {"$value": "#1F1218", "$type": "color"},
                    "accent": {"$value": "{color.brand.primary}", "$type": "color"},
                },
            },
            "typography": {
                "headline": {"$value": "Fraunces-Black", "$type": "fontFamily"},
                "script": {"$value": "DancingScript-Bold", "$type": "fontFamily"},
            },
            "spacing": {"cardPadding": {"$value": "24px", "$type": "dimension"}},
        }
        dtcg_path = os.path.join(tmp, "dtcg.json")
        out1 = os.path.join(tmp, "out_htpm")
        with open(dtcg_path, "w", encoding="utf-8") as f:
            json.dump(dtcg_tokens, f, ensure_ascii=False)
        assert run(["--tokens-json", dtcg_path, "--brand-name", "Hằng Thu Pharma", "--out-dir", out1]) == 0
        with open(os.path.join(out1, "brand_guidelines.json"), encoding="utf-8") as f:
            g1 = json.load(f)
        with open(os.path.join(out1, "brand-tokens.css"), encoding="utf-8") as f:
            css1 = f.read()
        assert g1["palette"]["primary"] == "#C91860"
        assert g1["tokens"]["colors"]["color.text.accent"] == "#C91860"
        assert len(g1["gradient_presets"]["silk_5stop"]["stops"]) == 5
        assert len(g1["gradient_presets"]["gold_5stop"]["stops"]) == 5
        assert g1["recommended_fonts"]["headline"] == "Fraunces-Black"
        assert "--grad-silk-5stop:" in css1 and "--grad-gold-5stop:" in css1 and ".grad-brand-silk" in css1
        checks += 1

        # 2) Figma REST Variables API ({r, g, b, a} 0..1) + cảnh báo độ tương phản thấp
        figma_api = {
            "meta": {
                "variables": {
                    "V1": {"name": "brand/primary", "resolvedType": "COLOR",
                           "valuesByMode": {"M1": {"r": 0.96, "g": 0.85, "b": 0.25, "a": 1}}},
                    "V2": {"name": "surface/background", "resolvedType": "COLOR",
                           "valuesByMode": {"M1": {"r": 1.0, "g": 0.99, "b": 0.96, "a": 1}}},
                    "V3": {"name": "text/primary", "resolvedType": "COLOR",
                           "valuesByMode": {"M1": {"r": 0.72, "g": 0.70, "b": 0.65, "a": 1}}},
                }
            }
        }
        api_path = os.path.join(tmp, "figma_vars.json")
        out2 = os.path.join(tmp, "out_low_contrast")
        with open(api_path, "w", encoding="utf-8") as f:
            json.dump(figma_api, f)
        with contextlib.redirect_stdout(io.StringIO()):
            assert run(["--tokens-json", api_path, "--brand-name", "Low Contrast Test", "--out-dir", out2]) == 0
        with open(os.path.join(out2, "brand_guidelines.json"), encoding="utf-8") as f:
            g2 = json.load(f)
        assert g2["contrast_audit"][0]["wcag_level"] == "FAIL"
        assert any("Độ tương phản thấp" in w for w in g2["warnings"])
        assert any("5-stop" in w for w in g2["warnings"])
        checks += 1

        # 3) Toán học WCAG 2.1 chuẩn (đen trên trắng == 21.0) & slug Tiếng Việt + list variables
        assert contrast_ratio("#000000", "#FFFFFF") == 21.0
        assert contrast_ratio("#FFFFFF", "#FFFFFF") == 1.0
        vi_data = {
            "variables": [
                {"name": "Nền sáng", "resolvedType": "COLOR", "value": "#FFFFFF"},
                {"name": "Màu chính", "resolvedType": "COLOR", "value": "rgba(11, 122, 83, 0.95)"},
            ]
        }
        g_vi, css_vi = build_brandkit(vi_data, "An Vượng")
        assert "--fig-mau-chinh: #0B7A53;" in css_vi
        assert g_vi["palette"]["background"] == "#FFFFFF"
        assert g_vi["palette"]["primary"] == "#0B7A53"
        checks += 1

        # 4) Thiếu tham số bắt buộc -> lỗi argparse sạch
        for bad in (["--brand-name", "MissingFile"], []):
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    run(bad)
                raise SystemExit(f"FAIL: chấp nhận tham số thiếu {bad}")
            except SystemExit as e:
                if e.code == 0 or (isinstance(e.code, str) and e.code.startswith("FAIL")):
                    raise
            checks += 1

        print(f"[figma-v7] {checks} checks passed")
        print("SELF_TEST_OK")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(run())
