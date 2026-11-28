#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hyperframes_render_preflight.py – V7 Tối Thượng
Pre-render checker for HyperFrames projects.

Checks performed:
  (a) index.html has valid FPS / data-duration attributes
  (b) Vietnamese font coverage from fonts_tvc_vi
  (c) Broken asset references (src="...", href="...")
  (d) 9:16 safe-zone warnings & free disk space

Usage:
  python hyperframes_render_preflight.py --project-dir ./my-project
  python hyperframes_render_preflight.py --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
FONTS_TVC_VI_DIR = Path(
    r"C:\AI\full studio\BO_KIEN_THUC_TVC_AI_PORTABLE"
    r"\03_TAI_NGUYEN_DUNG_CHUNG\fonts_tvc_vi"
)
SAFE_ZONE_9x16 = {
    "top_dead": 248,
    "bottom_dead": 1548,
    "left_margin": 52,
    "right_upper": 1026,   # X > 1026 when Y < 860
    "right_lower": 886,    # X > 886  when Y >= 860
    "split_y": 860,
    "canvas_w": 1080,
    "canvas_h": 1920,
}
MIN_FREE_DISK_GB = 2.0

# Vietnamese diacritics that must be renderable
_VIET_TEST_CHARS = "ăâđêôơưáàảãạắằẳẵặấầẩẫậéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ"


class Issue(NamedTuple):
    level: str   # ERROR | WARN
    code: str
    message: str


# ---------------------------------------------------------------------------
# (a) index.html FPS / duration validation
# ---------------------------------------------------------------------------
_RE_DATA_FPS = re.compile(r'data-fps\s*=\s*["\'](\d+(?:\.\d+)?)["\']', re.I)
_RE_DATA_DUR = re.compile(r'data-duration\s*=\s*["\'](\d+(?:\.\d+)?)["\']', re.I)
_RE_DATA_WIDTH = re.compile(r'data-width\s*=\s*["\'](\d+)["\']', re.I)
_RE_DATA_HEIGHT = re.compile(r'data-height\s*=\s*["\'](\d+)["\']', re.I)


def check_index_html(html_path: Path, fps: int | None, width: int | None,
                     height: int | None) -> list[Issue]:
    issues: list[Issue] = []
    if not html_path.exists():
        issues.append(Issue("ERROR", "NO_INDEX", f"{html_path} not found"))
        return issues

    text = html_path.read_text(encoding="utf-8", errors="replace")

    # FPS
    m_fps = _RE_DATA_FPS.search(text)
    if not m_fps:
        issues.append(Issue("ERROR", "NO_FPS", "data-fps attribute missing on root element"))
    else:
        found_fps = float(m_fps.group(1))
        if found_fps <= 0 or found_fps > 120:
            issues.append(Issue("ERROR", "BAD_FPS", f"data-fps={found_fps} is out of range (1-120)"))
        if fps and abs(found_fps - fps) > 0.01:
            issues.append(Issue("WARN", "FPS_MISMATCH",
                                f"data-fps={found_fps} differs from requested --fps={fps}"))

    # Duration
    m_dur = _RE_DATA_DUR.search(text)
    if not m_dur:
        issues.append(Issue("ERROR", "NO_DURATION", "data-duration attribute missing on root element"))
    else:
        found_dur = float(m_dur.group(1))
        if found_dur <= 0:
            issues.append(Issue("ERROR", "BAD_DURATION", f"data-duration={found_dur} must be > 0"))
        elif found_dur > 600:
            issues.append(Issue("WARN", "LONG_DURATION", f"data-duration={found_dur}s (>10 min) – render will be slow"))

    # Dimensions
    m_w = _RE_DATA_WIDTH.search(text)
    m_h = _RE_DATA_HEIGHT.search(text)
    if m_w and width and int(m_w.group(1)) != width:
        issues.append(Issue("WARN", "WIDTH_MISMATCH",
                            f"data-width={m_w.group(1)} differs from --width={width}"))
    if m_h and height and int(m_h.group(1)) != height:
        issues.append(Issue("WARN", "HEIGHT_MISMATCH",
                            f"data-height={m_h.group(1)} differs from --height={height}"))

    return issues


# ---------------------------------------------------------------------------
# (b) Vietnamese font detection
# ---------------------------------------------------------------------------
_RE_FONT_FACE = re.compile(
    r"@font-face\s*\{[^}]*?font-family\s*:\s*['\"]?([^'\";\}]+)['\"]?[^}]*?src\s*:\s*[^}]*?url\(\s*['\"]?([^'\")\s]+)",
    re.I | re.S,
)
_RE_FONT_FAMILY_CSS = re.compile(r"font-family\s*:\s*([^;]+)", re.I)


def check_fonts(html_path: Path, project_dir: Path) -> list[Issue]:
    issues: list[Issue] = []
    if not html_path.exists():
        return issues

    text = html_path.read_text(encoding="utf-8", errors="replace")
    # Also read any CSS files in the project
    css_texts = [text]
    for css_file in project_dir.rglob("*.css"):
        css_texts.append(css_file.read_text(encoding="utf-8", errors="replace"))
    full_text = "\n".join(css_texts)

    # Gather declared @font-face font files
    declared_fonts: dict[str, str] = {}
    for m in _RE_FONT_FACE.finditer(full_text):
        family = m.group(1).strip()
        src_path = m.group(2).strip()
        declared_fonts[family] = src_path

    # Gather used font-family values
    used_families: set[str] = set()
    for m in _RE_FONT_FAMILY_CSS.finditer(full_text):
        for fam in m.group(1).split(","):
            fam = fam.strip().strip("'\"")
            if fam and fam.lower() not in ("serif", "sans-serif", "monospace", "cursive", "fantasy", "inherit", "initial", "unset"):
                used_families.add(fam)

    # Check if any Vietnamese text exists in the project
    has_viet = bool(re.search(r"[" + _VIET_TEST_CHARS + r"]", full_text))

    if has_viet and not declared_fonts:
        issues.append(Issue("WARN", "NO_VIET_FONT",
                            "Vietnamese text detected but no @font-face declared – "
                            "system fonts may lack diacritics. Consider using fonts from fonts_tvc_vi."))

    # Check font file existence
    for family, src in declared_fonts.items():
        # Resolve relative to project
        font_path = project_dir / src.lstrip("/")
        if not font_path.exists():
            # Try fonts_tvc_vi
            alt = FONTS_TVC_VI_DIR / Path(src).name
            if alt.exists():
                issues.append(Issue("WARN", "FONT_PATH_FIXABLE",
                                    f"Font '{family}' not at '{src}' but found in fonts_tvc_vi: {alt}"))
            else:
                issues.append(Issue("ERROR", "FONT_MISSING",
                                    f"Font file for '{family}' not found: {src}"))

    return issues


# ---------------------------------------------------------------------------
# (c) Broken asset references
# ---------------------------------------------------------------------------
_RE_SRC = re.compile(r'(?:src|href|poster|data-src)\s*=\s*["\']([^"\']+)["\']', re.I)
_SKIP_PREFIXES = ("http://", "https://", "data:", "blob:", "#", "javascript:", "mailto:")


def check_assets(html_path: Path, project_dir: Path) -> list[Issue]:
    issues: list[Issue] = []
    if not html_path.exists():
        return issues

    # Gather all HTML/CSS/JS files
    all_files: list[Path] = []
    for ext in ("*.html", "*.css", "*.js"):
        all_files.extend(project_dir.rglob(ext))

    seen_refs: set[str] = set()
    for f in all_files:
        text = f.read_text(encoding="utf-8", errors="replace")
        for m in _RE_SRC.finditer(text):
            ref = m.group(1).strip()
            if ref in seen_refs:
                continue
            seen_refs.add(ref)
            if any(ref.lower().startswith(p) for p in _SKIP_PREFIXES):
                continue
            # Resolve relative to the file's directory
            resolved = (f.parent / ref).resolve()
            if not resolved.exists():
                # Also try project root
                resolved_root = (project_dir / ref.lstrip("/")).resolve()
                if not resolved_root.exists():
                    issues.append(Issue("ERROR", "ASSET_MISSING",
                                        f"Broken reference in {f.name}: {ref}"))
    return issues


# ---------------------------------------------------------------------------
# (d) 9:16 safe-zone & disk space
# ---------------------------------------------------------------------------
_RE_POS_XY = re.compile(
    r'(?:transform\s*:\s*translate\(?\s*(-?\d+(?:\.\d+)?)\s*px\s*,\s*(-?\d+(?:\.\d+)?)\s*px'
    r'|(?:left|right)\s*:\s*(-?\d+(?:\.\d+)?)(?:px)?'
    r'|(?:top|bottom)\s*:\s*(-?\d+(?:\.\d+)?)(?:px)?)',
    re.I,
)


def check_safe_zone(html_path: Path, width: int | None, height: int | None) -> list[Issue]:
    issues: list[Issue] = []
    w = width or 1080
    h = height or 1920

    # Only warn for 9:16 (portrait) aspect
    if w >= h:
        return issues  # landscape or square – skip

    if not html_path.exists():
        return issues

    text = html_path.read_text(encoding="utf-8", errors="replace")

    # Check for elements positioned in dead zones (heuristic)
    sz = SAFE_ZONE_9x16
    has_position_info = bool(_RE_POS_XY.search(text))
    if not has_position_info:
        issues.append(Issue("WARN", "SAFE_ZONE_UNCHECKED",
                            "9:16 safe-zone: no absolute pixel positions found – "
                            "verify manually that text/UI stays within "
                            f"X=[{sz['left_margin']}..{sz['right_lower']}], "
                            f"Y=[{sz['top_dead']}..{sz['bottom_dead']}] "
                            "(TikTok/Reels overlay zone)."))
    return issues


def check_disk_space(project_dir: Path) -> list[Issue]:
    issues: list[Issue] = []
    try:
        usage = shutil.disk_usage(project_dir)
        free_gb = usage.free / (1024 ** 3)
        if free_gb < MIN_FREE_DISK_GB:
            issues.append(Issue("ERROR", "LOW_DISK",
                                f"Only {free_gb:.1f} GB free on {project_dir.drive or project_dir.anchor} "
                                f"(need >= {MIN_FREE_DISK_GB} GB for render)"))
        elif free_gb < MIN_FREE_DISK_GB * 3:
            issues.append(Issue("WARN", "DISK_LOW",
                                f"Disk space is getting low: {free_gb:.1f} GB free"))
    except OSError as e:
        issues.append(Issue("WARN", "DISK_CHECK_FAIL", f"Could not check disk space: {e}"))
    return issues


# ---------------------------------------------------------------------------
# Aggregator
# ---------------------------------------------------------------------------
def run_preflight(project_dir: Path, fps: int | None = None,
                  width: int | None = None, height: int | None = None,
                  do_check_fonts: bool = True) -> list[Issue]:
    html_path = project_dir / "index.html"
    all_issues: list[Issue] = []

    all_issues.extend(check_index_html(html_path, fps, width, height))
    if do_check_fonts:
        all_issues.extend(check_fonts(html_path, project_dir))
    all_issues.extend(check_assets(html_path, project_dir))
    all_issues.extend(check_safe_zone(html_path, width, height))
    all_issues.extend(check_disk_space(project_dir))

    return all_issues


def format_report(issues: list[Issue]) -> str:
    if not issues:
        return "✓ Preflight PASSED – no issues found."
    errors = [i for i in issues if i.level == "ERROR"]
    warns = [i for i in issues if i.level == "WARN"]
    lines = [f"Preflight complete: {len(errors)} error(s), {len(warns)} warning(s)"]
    for i in issues:
        icon = "✗" if i.level == "ERROR" else "⚠"
        lines.append(f"  {icon} [{i.code}] {i.message}")
    if errors:
        lines.append("\n✗ BLOCKED – fix errors before rendering.")
    else:
        lines.append("\n✓ OK to render (review warnings above).")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
def _self_test() -> None:
    """Create a minimal temporary project, run all checks, verify behaviour."""
    with tempfile.TemporaryDirectory(prefix="hf_preflight_") as td:
        proj = Path(td)

        # --- Case 1: valid minimal project ---
        idx = proj / "index.html"
        idx.write_text(
            '<div data-fps="30" data-duration="10" data-width="1080" data-height="1920">'
            '  <div class="clip" data-start="0" data-duration="10">'
            '    <img src="assets/hero.png" />'
            '  </div>'
            '</div>',
            encoding="utf-8",
        )
        assets = proj / "assets"
        assets.mkdir()
        (assets / "hero.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        issues = run_preflight(proj, fps=30, width=1080, height=1920, do_check_fonts=True)
        # Should have safe-zone warn but no errors about missing assets
        error_codes = {i.code for i in issues if i.level == "ERROR"}
        assert "NO_INDEX" not in error_codes, "False NO_INDEX on valid project"
        assert "NO_FPS" not in error_codes, "False NO_FPS"
        assert "NO_DURATION" not in error_codes, "False NO_DURATION"
        assert "ASSET_MISSING" not in error_codes, "False ASSET_MISSING with existing asset"

        # --- Case 2: missing FPS / broken asset ---
        idx.write_text(
            '<div data-duration="5">'
            '  <img src="missing/photo.jpg" />'
            '</div>',
            encoding="utf-8",
        )
        issues2 = run_preflight(proj, do_check_fonts=False)
        codes2 = {i.code for i in issues2}
        assert "NO_FPS" in codes2, "Should detect missing data-fps"
        assert "ASSET_MISSING" in codes2, "Should detect broken asset ref"

        # --- Case 3: missing index.html ---
        idx.unlink()
        issues3 = run_preflight(proj, do_check_fonts=False)
        assert any(i.code == "NO_INDEX" for i in issues3), "Should detect missing index.html"

        # --- Case 4: FPS mismatch ---
        idx.write_text(
            '<div data-fps="24" data-duration="8"></div>',
            encoding="utf-8",
        )
        issues4 = run_preflight(proj, fps=30, do_check_fonts=False)
        assert any(i.code == "FPS_MISMATCH" for i in issues4), "Should detect FPS mismatch"

    print("SELF_TEST_OK")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="HyperFrames Render Pre-flight Checker V7",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--project-dir", type=str, help="Path to HyperFrames project directory")
    parser.add_argument("--fps", type=int, default=None, help="Expected FPS (e.g. 24, 30)")
    parser.add_argument("--width", type=int, default=None, help="Expected canvas width (e.g. 1080)")
    parser.add_argument("--height", type=int, default=None, help="Expected canvas height (e.g. 1920)")
    parser.add_argument("--check-fonts", action="store_true", default=True,
                        help="Check Vietnamese font coverage (default: on)")
    parser.add_argument("--no-check-fonts", dest="check_fonts", action="store_false",
                        help="Skip font checks")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    parser.add_argument("--self-test", action="store_true", help="Run built-in self-test")

    args = parser.parse_args()

    if args.self_test:
        _self_test()
        sys.exit(0)

    if not args.project_dir:
        parser.error("--project-dir is required (or use --self-test)")

    proj = Path(args.project_dir).resolve()
    if not proj.is_dir():
        print(f"✗ Not a directory: {proj}", file=sys.stderr)
        sys.exit(1)

    issues = run_preflight(proj, args.fps, args.width, args.height, args.check_fonts)

    if args.json:
        print(json.dumps([i._asdict() for i in issues], ensure_ascii=False, indent=2))
    else:
        print(format_report(issues))

    has_errors = any(i.level == "ERROR" for i in issues)
    sys.exit(1 if has_errors else 0)


if __name__ == "__main__":
    main()
