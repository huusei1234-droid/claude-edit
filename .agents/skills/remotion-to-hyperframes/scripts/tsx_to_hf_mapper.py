#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tsx_to_hf_mapper.py – V7 Tối Thượng
Analyse a Remotion .tsx file and emit a skeleton HyperFrames HTML project.

Mapped Remotion constructs:
  • <AbsoluteFill>  → <div style="position:absolute;inset:0">
  • <Sequence from={f} durationInFrames={d}>  → <div class="clip" data-start="..." data-duration="...">
  • spring({frame, fps, config})  → gsap.to with GSAP ease
  • interpolate(frame, [a,b], [c,d])  → gsap.fromTo keyframes
  • <Audio src="..."/>  → <audio src="..." data-has-audio="true">

Usage:
  python tsx_to_hf_mapper.py --tsx Composition.tsx --out-html index.html
  python tsx_to_hf_mapper.py --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# AST-lite: regex-based Remotion TSX parser
# ---------------------------------------------------------------------------

# Remotion component patterns
_RE_COMPOSITION_FPS = re.compile(
    r'(?:<Composition[^>]*?\bfps\s*=\s*\{?\s*(\d+)\s*\}?)', re.S
)
_RE_COMPOSITION_DUR = re.compile(
    r'(?:<Composition[^>]*?\bdurationInFrames\s*=\s*\{?\s*(\d+)\s*\}?)', re.S
)
_RE_COMPOSITION_W = re.compile(
    r'(?:<Composition[^>]*?\bwidth\s*=\s*\{?\s*(\d+)\s*\}?)', re.S
)
_RE_COMPOSITION_H = re.compile(
    r'(?:<Composition[^>]*?\bheight\s*=\s*\{?\s*(\d+)\s*\}?)', re.S
)

_RE_SEQUENCE = re.compile(
    r'<Sequence\b([^>]*?)(?:/>|>(.*?)</Sequence\s*>)', re.S
)
_RE_SEQ_FROM = re.compile(r'\bfrom\s*=\s*\{?\s*(\d+)\s*\}?')
_RE_SEQ_DUR = re.compile(r'\bdurationInFrames\s*=\s*\{?\s*(\d+)\s*\}?')
_RE_SEQ_NAME = re.compile(r'\bname\s*=\s*["\']([^"\']+)["\']')

_RE_ABSOLUTE_FILL = re.compile(r'<AbsoluteFill\b([^>]*?)(?:/>|>(.*?)</AbsoluteFill\s*>)', re.S)
_RE_AUDIO = re.compile(r'<Audio\b([^>]*?)/?\s*>', re.S)
_RE_VIDEO = re.compile(r'<(?:OffthreadVideo|Video)\b([^>]*?)/?\s*>', re.S)
_RE_IMG = re.compile(r'<Img\b([^>]*?)/?\s*>', re.S)
_RE_SRC = re.compile(
    r"""\bsrc\s*=\s*(?:"""
    r"""["\']([^"\']+)["\']"""          # src="path" or src='path'
    r"""|"""
    r"""\{\s*staticFile\s*\(\s*["\']([^"\']+)["\']\s*\)\s*\}"""  # src={staticFile('path')}
    r"""|"""
    r"""\{\s*["\']([^"\']+)["\']\s*\}"""  # src={"path"}
    r""")""",
    re.S,
)
_RE_STATIC_FILE = re.compile(r'staticFile\s*\(\s*["\']([^"\']+)["\']\s*\)')


def _extract_src(match: re.Match) -> Optional[str]:
    """Extract the src path from _RE_SRC multi-group match."""
    for g in match.groups():
        if g:
            # If it was staticFile('x'), resolve to x
            sf = _RE_STATIC_FILE.search(g)
            if sf:
                return sf.group(1)
            return g
    return None

_RE_SPRING = re.compile(
    r'spring\s*\(\s*\{[^}]*?frame[^}]*?\}', re.S
)
_RE_INTERPOLATE = re.compile(
    r'interpolate\s*\(\s*\w+\s*,\s*\[([^\]]+)\]\s*,\s*\[([^\]]+)\]', re.S
)
_RE_INTERPOLATE_COLORS = re.compile(
    r'interpolateColors\s*\(\s*\w+\s*,\s*\[([^\]]+)\]\s*,\s*\[([^\]]+)\]', re.S
)

_RE_USE_CURRENT_FRAME = re.compile(r'\buseCurrentFrame\s*\(\s*\)')
_RE_USE_VIDEO_CONFIG = re.compile(r'\buseVideoConfig\s*\(\s*\)')


@dataclass
class SequenceInfo:
    name: str
    from_frame: int
    duration_frames: int
    children_raw: str = ""
    has_audio: bool = False
    audio_src: str = ""
    has_video: bool = False
    video_src: str = ""
    has_img: bool = False
    img_src: str = ""
    has_spring: bool = False
    has_interpolate: bool = False
    interpolate_ranges: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class ParseResult:
    fps: int = 30
    duration_frames: int = 300
    width: int = 1920
    height: int = 1080
    sequences: list[SequenceInfo] = field(default_factory=list)
    has_spring: bool = False
    has_interpolate: bool = False
    has_current_frame: bool = False
    static_files: list[str] = field(default_factory=list)
    loose_audios: list[str] = field(default_factory=list)
    loose_videos: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def parse_tsx(source: str) -> ParseResult:
    """Parse Remotion TSX source into a structured result."""
    r = ParseResult()

    # Composition metadata
    m = _RE_COMPOSITION_FPS.search(source)
    if m:
        r.fps = int(m.group(1))
    m = _RE_COMPOSITION_DUR.search(source)
    if m:
        r.duration_frames = int(m.group(1))
    m = _RE_COMPOSITION_W.search(source)
    if m:
        r.width = int(m.group(1))
    m = _RE_COMPOSITION_H.search(source)
    if m:
        r.height = int(m.group(1))

    r.has_spring = bool(_RE_SPRING.search(source))
    r.has_interpolate = bool(_RE_INTERPOLATE.search(source))
    r.has_current_frame = bool(_RE_USE_CURRENT_FRAME.search(source))

    # Static files
    for m in _RE_STATIC_FILE.finditer(source):
        r.static_files.append(m.group(1))

    # Sequences
    seq_id = 0
    for m in _RE_SEQUENCE.finditer(source):
        attrs = m.group(1) or ""
        body = m.group(2) or ""
        seq_id += 1

        name_m = _RE_SEQ_NAME.search(attrs)
        from_m = _RE_SEQ_FROM.search(attrs)
        dur_m = _RE_SEQ_DUR.search(attrs)

        name = name_m.group(1) if name_m else f"scene-{seq_id}"
        from_f = int(from_m.group(1)) if from_m else 0
        dur_f = int(dur_m.group(1)) if dur_m else r.duration_frames - from_f

        seq = SequenceInfo(
            name=name,
            from_frame=from_f,
            duration_frames=dur_f,
            children_raw=body.strip(),
        )

        # Audio inside sequence
        audio_m = _RE_AUDIO.search(body)
        if audio_m:
            seq.has_audio = True
            src_m = _RE_SRC.search(audio_m.group(0))
            if src_m:
                seq.audio_src = _extract_src(src_m) or ""

        # Video inside sequence
        vid_m = _RE_VIDEO.search(body)
        if vid_m:
            seq.has_video = True
            src_m = _RE_SRC.search(vid_m.group(0))
            if src_m:
                seq.video_src = _extract_src(src_m) or ""

        # Img
        img_m = _RE_IMG.search(body)
        if img_m:
            seq.has_img = True
            src_m = _RE_SRC.search(img_m.group(0))
            if src_m:
                seq.img_src = _extract_src(src_m) or ""

        seq.has_spring = bool(_RE_SPRING.search(body))
        seq.has_interpolate = bool(_RE_INTERPOLATE.search(body))

        for im in _RE_INTERPOLATE.finditer(body):
            seq.interpolate_ranges.append((im.group(1).strip(), im.group(2).strip()))

        r.sequences.append(seq)

    # Loose audio/video outside Sequences
    for m in _RE_AUDIO.finditer(source):
        src_m = _RE_SRC.search(m.group(0))
        if src_m:
            val = _extract_src(src_m)
            if val:
                r.loose_audios.append(val)
    for m in _RE_VIDEO.finditer(source):
        src_m = _RE_SRC.search(m.group(0))
        if src_m:
            val = _extract_src(src_m)
            if val:
                r.loose_videos.append(val)

    if not r.sequences:
        r.warnings.append("No <Sequence> found – entire composition mapped as single clip")

    return r


# ---------------------------------------------------------------------------
# HTML/GSAP emitter
# ---------------------------------------------------------------------------

def _resolve_src(src: str) -> str:
    """Convert source paths to HyperFrames-relative paths."""
    # staticFile() paths — _extract_src already pulls out the inner name
    sf = _RE_STATIC_FILE.search(src)
    if sf:
        return f"assets/{sf.group(1)}"
    # Strip leading public/
    if src.startswith("public/"):
        return "assets/" + src[7:]
    # Plain filename → assets/
    if "/" not in src and "\\" not in src:
        return f"assets/{src}"
    return src


def _spring_to_gsap_ease() -> str:
    return '"elastic.out(1, 0.5)"'


def _frames_to_sec(frames: int, fps: int) -> str:
    return f"{frames / fps:.3f}"


def emit_html(parsed: ParseResult) -> str:
    fps = parsed.fps
    total_dur = parsed.duration_frames / fps

    clips_html = []
    gsap_lines = []
    audio_tags = []

    if not parsed.sequences:
        # Single-clip fallback
        clips_html.append(
            f'    <div id="scene-1" class="clip" data-start="0" '
            f'data-duration="{total_dur:.3f}" '
            f'style="position:absolute;inset:0;">\n'
            f'      <!-- TODO: translate component content here -->\n'
            f'    </div>'
        )
    else:
        for i, seq in enumerate(parsed.sequences):
            start_s = _frames_to_sec(seq.from_frame, fps)
            dur_s = _frames_to_sec(seq.duration_frames, fps)
            sid = re.sub(r'[^a-zA-Z0-9_-]', '-', seq.name)

            inner_parts = []

            if seq.has_video and seq.video_src:
                resolved = _resolve_src(seq.video_src)
                inner_parts.append(
                    f'      <video src="{resolved}" muted data-has-audio="false" '
                    f'style="width:100%;height:100%;object-fit:cover;"></video>'
                )
            if seq.has_img and seq.img_src:
                resolved = _resolve_src(seq.img_src)
                inner_parts.append(
                    f'      <img src="{resolved}" style="width:100%;height:100%;object-fit:cover;" />'
                )
            if seq.has_audio and seq.audio_src:
                resolved = _resolve_src(seq.audio_src)
                audio_tags.append(
                    f'    <audio src="{resolved}" data-has-audio="true" '
                    f'data-start="{start_s}" data-duration="{dur_s}"></audio>'
                )

            if not inner_parts:
                inner_parts.append(
                    f'      <!-- TODO: translate <{seq.name}> content -->'
                )

            inner = "\n".join(inner_parts)
            clips_html.append(
                f'    <div id="{sid}" class="clip" data-start="{start_s}" '
                f'data-duration="{dur_s}" '
                f'style="position:absolute;inset:0;">\n{inner}\n'
                f'    </div>'
            )

            # GSAP timeline entries
            if seq.has_spring:
                gsap_lines.append(
                    f'    // {seq.name}: spring() → elastic ease\n'
                    f'    tl.from("#{sid}", '
                    f'{{scale: 0, ease: {_spring_to_gsap_ease()}, duration: {dur_s}}}, '
                    f'"{start_s}");'
                )
            if seq.has_interpolate:
                for input_range, output_range in seq.interpolate_ranges:
                    gsap_lines.append(
                        f'    // {seq.name}: interpolate [{input_range}] → [{output_range}]\n'
                        f'    tl.fromTo("#{sid}", '
                        f'{{/* from: {output_range.split(",")[0].strip()} */}}, '
                        f'{{/* to: {output_range.split(",")[-1].strip()} */}}, '
                        f'"{start_s}");'
                    )

    clips_block = "\n\n".join(clips_html)
    audio_block = "\n".join(audio_tags) if audio_tags else ""

    # If global spring/interpolate detected but not per-sequence, add skeleton comments
    if not gsap_lines and (parsed.has_spring or parsed.has_interpolate):
        gsap_lines.append("    // Global spring() / interpolate() detected in component scope")
        gsap_lines.append("    // TODO: map animated properties to GSAP tweens per clip")
        if parsed.has_spring:
            gsap_lines.append(
                f'    // spring() → elastic ease suggestion:\n'
                f'    // tl.from("<target>", {{scale: 0, ease: {_spring_to_gsap_ease()}, duration: 0.5}}, "0");'
            )
        if parsed.has_interpolate:
            gsap_lines.append(
                '    // interpolate() → gsap.fromTo suggestion:\n'
                '    // tl.fromTo("<target>", {opacity: 0}, {opacity: 1, duration: 1}, "0");'
            )

    gsap_script = ""
    if gsap_lines:
        gsap_body = "\n".join(gsap_lines)
        gsap_script = textwrap.dedent(f"""\
  <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
  <script>
  window.__timelines = (rootEl) => {{
    const tl = gsap.timeline();
{gsap_body}
    return tl;
  }};
  </script>""")

    # Loose audios
    for src in parsed.loose_audios:
        resolved = _resolve_src(src)
        audio_block += f'\n    <audio src="{resolved}" data-has-audio="true"></audio>'

    html = textwrap.dedent(f"""\
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{ width: 100%; height: 100%; overflow: hidden; background: #000; }}
  </style>
</head>
<body>
  <!-- Generated by tsx_to_hf_mapper.py V7 – review and refine -->
  <div data-fps="{fps}" data-duration="{total_dur:.3f}"
       data-width="{parsed.width}" data-height="{parsed.height}"
       style="position:relative;width:{parsed.width}px;height:{parsed.height}px;overflow:hidden;">

{clips_block}

{audio_block}
  </div>

{gsap_script}
</body>
</html>""")

    return html


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
_SAMPLE_TSX = textwrap.dedent("""\
import { Composition, AbsoluteFill, Sequence, Audio, Img, useCurrentFrame, interpolate, spring } from 'remotion';

export const MyVideo: React.FC = () => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 30], [0, 1]);
  const scale = spring({ frame, fps: 30, config: { damping: 10 } });

  return (
    <AbsoluteFill style={{ backgroundColor: '#1a1a2e' }}>
      <Sequence from={0} durationInFrames={90} name="intro">
        <Img src={staticFile('hero.png')} />
      </Sequence>
      <Sequence from={90} durationInFrames={120} name="main-content">
        <AbsoluteFill>
          <h1 style={{ opacity, transform: `scale(${scale})` }}>Hello</h1>
        </AbsoluteFill>
        <Audio src={staticFile('bgm.mp3')} />
      </Sequence>
      <Sequence from={210} durationInFrames={90} name="outro">
        <AbsoluteFill>
          <h2>Goodbye</h2>
        </AbsoluteFill>
      </Sequence>
    </AbsoluteFill>
  );
};

export const Root: React.FC = () => (
  <Composition id="MyVideo" component={MyVideo}
    fps={30} durationInFrames={300} width={1080} height={1920} />
);
""")


def _self_test() -> None:
    result = parse_tsx(_SAMPLE_TSX)

    # Metadata
    assert result.fps == 30, f"FPS should be 30, got {result.fps}"
    assert result.duration_frames == 300, f"Duration should be 300, got {result.duration_frames}"
    assert result.width == 1080, f"Width should be 1080, got {result.width}"
    assert result.height == 1920, f"Height should be 1920, got {result.height}"

    # Sequences
    assert len(result.sequences) == 3, f"Should find 3 sequences, got {len(result.sequences)}"
    assert result.sequences[0].name == "intro"
    assert result.sequences[0].from_frame == 0
    assert result.sequences[0].duration_frames == 90
    assert result.sequences[1].name == "main-content"
    assert result.sequences[1].from_frame == 90
    assert result.sequences[1].has_audio is True
    assert result.sequences[2].name == "outro"

    # Global flags
    assert result.has_spring is True, "Should detect spring()"
    assert result.has_interpolate is True, "Should detect interpolate()"
    assert result.has_current_frame is True, "Should detect useCurrentFrame()"

    # HTML emission
    html = emit_html(result)
    assert 'data-fps="30"' in html, "HTML should contain data-fps"
    assert 'data-duration="10.000"' in html, "HTML should contain data-duration"
    assert 'data-width="1080"' in html, "HTML should contain data-width"
    assert 'class="clip"' in html, "HTML should contain clip class"
    assert 'id="intro"' in html, "HTML should contain intro id"
    assert 'id="main-content"' in html, "HTML should contain main-content id"
    assert 'data-has-audio="true"' in html, "HTML should contain audio tag"
    assert "window.__timelines" in html, "HTML should contain GSAP timeline"
    assert "elastic" in html, "HTML should map spring to elastic ease"

    # Write test
    with tempfile.TemporaryDirectory(prefix="tsx_map_") as td:
        out = Path(td) / "test_output.html"
        out.write_text(html, encoding="utf-8")
        read_back = out.read_text(encoding="utf-8")
        assert 'data-fps="30"' in read_back, "Written file should be valid"

    print("SELF_TEST_OK")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Remotion TSX → HyperFrames HTML Mapper V7",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--tsx", type=str, help="Path to Remotion .tsx source file")
    parser.add_argument("--out-html", type=str, default=None,
                        help="Output HTML path (default: stdout)")
    parser.add_argument("--json", action="store_true",
                        help="Output parse result as JSON instead of HTML")
    parser.add_argument("--self-test", action="store_true",
                        help="Run built-in self-test")

    args = parser.parse_args()

    if args.self_test:
        _self_test()
        sys.exit(0)

    if not args.tsx:
        parser.error("--tsx is required (or use --self-test)")

    tsx_path = Path(args.tsx).resolve()
    if not tsx_path.is_file():
        print(f"✗ File not found: {tsx_path}", file=sys.stderr)
        sys.exit(1)

    source = tsx_path.read_text(encoding="utf-8", errors="replace")
    parsed = parse_tsx(source)

    if args.json:
        # Serialize parse result
        from dataclasses import asdict
        print(json.dumps(asdict(parsed), ensure_ascii=False, indent=2))
    else:
        html = emit_html(parsed)
        if args.out_html:
            out = Path(args.out_html)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(html, encoding="utf-8")
            print(f"✓ Written to {out}")
            if parsed.warnings:
                for w in parsed.warnings:
                    print(f"  ⚠ {w}")
        else:
            print(html)

    sys.exit(0)


if __name__ == "__main__":
    main()
