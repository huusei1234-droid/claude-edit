# -*- coding: utf-8 -*-
"""
remotion_word_glow_builder.py — Công cụ V7 (Remotion Captions)

Sinh component Remotion `.tsx` phụ đề TỪNG TỪ PHÁT SÁNG GIỮ MÀU (word-glow keep-color)
chuẩn Face-Safe & Box-Safe trong vùng an toàn 9:16 (1080x1920 @ 30fps):
  - Từ đang đọc: màu nhấn + quầng sáng mạnh + scale 1.08.
  - Từ đã đọc: GIỮ NGUYÊN màu nhấn (glow dịu dần) -> không trả về trắng.
  - Từ chưa đọc: trắng mờ 0.55.
  - Mỗi trang tối đa 7 từ / 2 dòng, mỗi dòng ước lượng <= 680px (không chạm cột nút X=886).
  - Khung phụ đề luôn nằm trong Y∈[250..1545], nửa dưới X∈[54..884].
  - Face-Safe: tránh hộp mặt (faceBox). Box-Safe: tránh mọi hộp sản phẩm/UI (avoidBoxes).
    Chọn slot ứng viên đầu tiên không giao nhau: [dưới 1360..1540] -> [giữa-dưới 1180..1360] -> [trên 260..440].

Đầu vào --words-json chấp nhận:
  * Mảng Caption Remotion: [{"text","startMs","endMs",...}]
  * Mảng Whisper: [{"word","start","end"}] (giây)
  * Object: {"words":[...]} hoặc {"captions":[...]} hoặc {"segments":[{"words":[...]}]}

CLI:
  python -X utf8 remotion_word_glow_builder.py --words-json words.json --out-tsx src/WordGlowCaptions.tsx
  python -X utf8 remotion_word_glow_builder.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

WIDTH = 1080
HEIGHT = 1920
FPS = 30
SAFE_TOP = 250
SAFE_BOTTOM = 1545
SAFE_LEFT = 54
SAFE_RIGHT_UPPER = 1024
SAFE_RIGHT_LOWER = 884
LOWER_SPLIT_Y = 860

FONT_SIZE = 58
CHAR_W_RATIO = 0.56          # ước lượng bề rộng ký tự / fontSize (font đậm sans)
SPACE_W_RATIO = 0.30
MAX_LINE_PX = 680
MAX_WORDS_PER_PAGE = 7
MAX_LINES = 2
MAX_PAGE_MS = 2200
GAP_BREAK_MS = 450           # khoảng lặng > 0.45s -> sang trang mới
BOX_W = 760                  # khung caption 120..880 (tâm 500) — chữ dòng <= 680 + padding 40
BOX_H = 160
CAPTION_CENTER_X = 500       # 120..880 <= 884

SLOTS = [  # (tên, y) — thứ tự ưu tiên tránh mặt / hộp sản phẩm
    ("lower", 1375),
    ("mid_lower", 1190),
    ("mid_center", 980),
    ("upper", 255),
]
DEFAULT_FACE_BOX = {"x": 300, "y": 380, "w": 480, "h": 560}  # 300..780, 380..940
DEFAULT_HIGHLIGHT = "#FFD400"


@dataclass
class Word:
    text: str
    start_ms: int
    end_ms: int


@dataclass
class Page:
    start_ms: int
    end_ms: int
    lines: list[list[Word]] = field(default_factory=list)
    vis_start_ms: int = 0
    vis_end_ms: int = 0

    @property
    def words(self) -> list[Word]:
        return [w for ln in self.lines for w in ln]


# ----------------------------------------------------------------------------
# Hình học
# ----------------------------------------------------------------------------
def rects_intersect(a: dict, b: dict) -> bool:
    return not (
        a["x"] + a["w"] <= b["x"]
        or b["x"] + b["w"] <= a["x"]
        or a["y"] + a["h"] <= b["y"]
        or b["y"] + b["h"] <= a["y"]
    )


def box_violations(b: dict) -> list[str]:
    errs = []
    if b["y"] < SAFE_TOP:
        errs.append("top")
    if b["y"] + b["h"] > SAFE_BOTTOM:
        errs.append("bottom")
    if b["x"] < SAFE_LEFT:
        errs.append("left")
    lim = SAFE_RIGHT_LOWER if b["y"] + b["h"] > LOWER_SPLIT_Y else SAFE_RIGHT_UPPER
    if b["x"] + b["w"] > lim:
        errs.append("right")
    return errs


def slot_box(y: int) -> dict:
    return {"x": CAPTION_CENTER_X - BOX_W // 2, "y": y, "w": BOX_W, "h": BOX_H}


def choose_slot(face_box: dict | None, avoid_boxes: list[dict] | None) -> tuple[str, dict]:
    obstacles = ([face_box] if face_box else []) + list(avoid_boxes or [])
    for name, y in SLOTS:
        b = slot_box(y)
        if not any(rects_intersect(b, o) for o in obstacles):
            return name, b
    name, y = SLOTS[0]
    return name + "_fallback", slot_box(y)


# ----------------------------------------------------------------------------
# Chuẩn hoá đầu vào & phân trang
# ----------------------------------------------------------------------------
def _to_ms(v, is_seconds: bool) -> int:
    f = float(v)
    return int(round(f * 1000)) if is_seconds else int(round(f))


def normalize_words(data) -> list[Word]:
    if isinstance(data, dict):
        if "segments" in data:
            items = [w for seg in data["segments"] for w in seg.get("words", [])]
        else:
            items = data.get("words") or data.get("captions") or []
    else:
        items = data
    out: list[Word] = []
    for it in items:
        if "startMs" in it:
            text = str(it.get("text", "")).strip()
            s, e = _to_ms(it["startMs"], False), _to_ms(it.get("endMs", it["startMs"]), False)
        else:
            text = str(it.get("word", it.get("text", ""))).strip()
            s, e = _to_ms(it["start"], True), _to_ms(it.get("end", it["start"]), True)
        if not text:
            continue
        if e <= s:
            e = s + 200
        out.append(Word(text, s, e))
    out.sort(key=lambda w: w.start_ms)
    # Chống chồng lấn: start từ sau >= end từ trước
    for a, b in zip(out, out[1:]):
        if b.start_ms < a.end_ms:
            a.end_ms = max(a.start_ms + 1, b.start_ms)
    return out


def word_px(text: str) -> float:
    return len(text) * FONT_SIZE * CHAR_W_RATIO


def line_px(words: list[Word]) -> float:
    if not words:
        return 0.0
    return sum(word_px(w.text) for w in words) + (len(words) - 1) * FONT_SIZE * SPACE_W_RATIO


def paginate(words: list[Word]) -> list[Page]:
    pages: list[Page] = []
    cur: Page | None = None

    def close():
        nonlocal cur
        if cur and cur.words:
            cur.end_ms = cur.words[-1].end_ms
            pages.append(cur)
        cur = None

    for w in words:
        if cur is None:
            cur = Page(w.start_ms, w.end_ms, [[]])
        else:
            last = cur.words[-1]
            too_long = w.end_ms - cur.start_ms > MAX_PAGE_MS
            gap = w.start_ms - last.end_ms > GAP_BREAK_MS
            full = len(cur.words) >= MAX_WORDS_PER_PAGE
            punct = bool(re.search(r"[.!?…]$", last.text))
            if too_long or gap or full or punct:
                close()
                cur = Page(w.start_ms, w.end_ms, [[]])
        assert cur is not None
        line = cur.lines[-1]
        if line and line_px(line + [w]) > MAX_LINE_PX:
            if len(cur.lines) >= MAX_LINES:
                close()
                cur = Page(w.start_ms, w.end_ms, [[]])
            else:
                cur.lines.append([])
        cur.lines[-1].append(w)
    close()
    assign_page_windows(pages)
    return pages


def assign_page_windows(pages: list[Page]) -> None:
    """Gán cửa sổ hiển thị [vis_start_ms, vis_end_ms) không chồng lấn giữa các trang."""
    for i, p in enumerate(pages):
        prev_end = pages[i - 1].vis_end_ms if i > 0 else 0
        p.vis_start_ms = max(prev_end, p.start_ms - 120)
        if i == len(pages) - 1:
            p.vis_end_ms = p.end_ms + 200
        else:
            gap = pages[i + 1].start_ms - p.end_ms
            if gap >= 300:
                p.vis_end_ms = p.end_ms + 180
            elif gap >= 80:
                p.vis_end_ms = p.end_ms + gap // 2
            else:
                p.vis_end_ms = max(p.end_ms, pages[i + 1].start_ms)


# ----------------------------------------------------------------------------
# TSX
# ----------------------------------------------------------------------------
TSX_TEMPLATE = r'''/**
 * __COMP__.tsx — Sinh tự động bởi remotion_word_glow_builder.py (Công cụ V7)
 * Phụ đề từng từ phát sáng GIỮ MÀU · Face-Safe & Box-Safe · Vùng an toàn 9:16 (1080x1920 @ 30fps)
 *   Khung caption luôn trong Y∈[250..1545]; nửa dưới (Y>=860) X∈[54..884]; mỗi dòng <= 680px.
 *
 * Dùng:  <__COMP__ faceBox={{x:300,y:380,w:480,h:560}} avoidBoxes={[productBox]} />
 * Đặt trong <AbsoluteFill> của composition 1080x1920 @ 30fps.
 */
import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';

export type Box = {x: number; y: number; w: number; h: number};
type W = {t: string; s: number; e: number};
type P = {s: number; e: number; vs: number; ve: number; lines: W[][]};

export const SAFE = {
  top: __SAFE_TOP__,
  bottom: __SAFE_BOTTOM__,
  left: __SAFE_LEFT__,
  rightUpper: __SAFE_RIGHT_UPPER__,
  rightLower: __SAFE_RIGHT_LOWER__,
  lowerSplitY: __LOWER_SPLIT_Y__,
} as const;

const PAGES: P[] = __PAGES_JSON__;

const SLOTS: {name: string; box: Box}[] = __SLOTS_JSON__;

const intersects = (a: Box, b: Box) =>
  !(a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y);

const isSafe = (b: Box) => {
  const lim = b.y + b.h > SAFE.lowerSplitY ? SAFE.rightLower : SAFE.rightUpper;
  return b.y >= SAFE.top && b.y + b.h <= SAFE.bottom && b.x >= SAFE.left && b.x + b.w <= lim;
};

/** Face-Safe & Box-Safe: chọn slot an toàn đầu tiên không đè mặt / sản phẩm / thẻ UI. */
export const pickCaptionSlot = (faceBox?: Box | null, avoidBoxes: Box[] = []): Box => {
  const obstacles = [...(faceBox ? [faceBox] : []), ...avoidBoxes];
  for (const s of SLOTS) {
    if (isSafe(s.box) && !obstacles.some((o) => intersects(s.box, o))) return s.box;
  }
  return SLOTS[0].box;
};

export type __COMP__Props = {
  faceBox?: Box | null;
  avoidBoxes?: Box[];
  highlight?: string;
  baseColor?: string;
  fontFamily?: string;
  fontSize?: number;
  offsetMs?: number;
};

const hexToRgba = (hex: string, a: number) => {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
};

export const __COMP__: React.FC<__COMP__Props> = ({
  faceBox = __FACE_JSON__,
  avoidBoxes = __AVOID_JSON__,
  highlight = '__HIGHLIGHT__',
  baseColor = '#FFFFFF',
  fontFamily = "'Be Vietnam Pro', 'Montserrat', sans-serif",
  fontSize = __FONT_SIZE__,
  offsetMs = 0,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const ms = (frame / fps) * 1000 - offsetMs;
  const page = PAGES.find((p) => ms >= p.vs && ms < p.ve);
  if (!page) return null;

  const box = pickCaptionSlot(faceBox, avoidBoxes);
  // Bidirectional Blur-Focus: vào êm (tối đa 8f), ra êm ở khoảng nghỉ/kết thúc (tối đa 6f)
  const inDur = Math.min((8 / fps) * 1000, Math.max(80, page.s - page.vs + 90));
  const outTail = Math.max(0, page.ve - page.e);
  const pIn = interpolate(ms, [page.vs, page.vs + inDur], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });
  const pOut =
    outTail >= 80
      ? interpolate(ms, [page.ve - Math.min((6 / fps) * 1000, outTail), page.ve], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        })
      : 0;
  const blur = (1 - pIn) * 18 + pOut * 14;

  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div
        style={{
          position: 'absolute',
          left: box.x,
          top: box.y,
          width: box.w,
          height: box.h,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: Math.round(fontSize * 0.1),
          padding: '0 40px',
          boxSizing: 'border-box',
          overflow: 'visible',
          filter: `blur(${blur.toFixed(2)}px)`,
          transform: `scale(${(0.92 + 0.08 * pIn).toFixed(4)})`,
          opacity: pIn * (1 - pOut),
        }}
      >
        {page.lines.map((line, li) => (
          <div
            key={li}
            style={{
              maxWidth: __MAX_LINE_PX__,
              display: 'flex',
              flexWrap: 'nowrap',
              justifyContent: 'center',
              columnGap: Math.round(fontSize * 0.3),
              fontFamily,
              fontSize,
              fontWeight: 900,
              lineHeight: 1.24,
              paddingTop: '0.14em',
              paddingBottom: '0.08em', // chừa chỗ dấu tiếng Việt trên & dưới
              whiteSpace: 'nowrap',
            }}
          >
            {line.map((w, wi) => {
              const active = ms >= w.s && ms < w.e;
              const spoken = ms >= w.e;
              const tAct = interpolate(ms, [w.s - 40, w.s + 60], [0, 1], {
                extrapolateLeft: 'clamp',
                extrapolateRight: 'clamp',
              });
              const decay = spoken
                ? interpolate(ms, [w.e, w.e + 350], [1, 0.35], {
                    extrapolateLeft: 'clamp',
                    extrapolateRight: 'clamp',
                  })
                : tAct;
              const lit = active || spoken; // GIỮ MÀU sau khi đã đọc
              const glow = lit ? decay : 0;
              const scale = active ? 1 + 0.08 * tAct : 1;
              return (
                <span
                  key={wi}
                  style={{
                    display: 'inline-block',
                    color: lit ? highlight : baseColor,
                    opacity: lit ? 1 : 0.55,
                    transform: `scale(${scale.toFixed(3)})`,
                    WebkitTextStroke: `${Math.max(2, Math.round(fontSize * 0.07))}px rgba(0,0,0,0.9)`,
                    paintOrder: 'stroke fill',
                    textShadow: [
                      '0 3px 10px rgba(0,0,0,0.65)',
                      `0 0 ${Math.round(8 + 18 * glow)}px ${hexToRgba(highlight, 0.85 * glow)}`,
                      `0 0 ${Math.round(24 + 36 * glow)}px ${hexToRgba(highlight, 0.45 * glow)}`,
                    ].join(', '),
                  }}
                >
                  {w.t}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

export default __COMP__;
'''

COMP_RE = re.compile(r"^[A-Z][A-Za-z0-9]{1,63}$")


def pages_to_json(pages: list[Page]) -> str:
    data = [
        {
            "s": p.start_ms,
            "e": p.end_ms,
            "vs": p.vis_start_ms,
            "ve": p.vis_end_ms,
            "lines": [[{"t": w.text, "s": w.start_ms, "e": w.end_ms} for w in ln] for ln in p.lines],
        }
        for p in pages
    ]
    return json.dumps(data, ensure_ascii=False, indent=1)


def validate_pages(pages: list[Page]) -> list[str]:
    errs = []
    for i, p in enumerate(pages):
        if len(p.lines) > MAX_LINES:
            errs.append(f"page{i}: {len(p.lines)} dòng")
        if len(p.words) > MAX_WORDS_PER_PAGE:
            errs.append(f"page{i}: {len(p.words)} từ")
        for ln in p.lines:
            if len(ln) > 1 and line_px(ln) > MAX_LINE_PX:
                errs.append(f"page{i}: dòng {line_px(ln):.0f}px > {MAX_LINE_PX}")
    for name, y in SLOTS:
        v = box_violations(slot_box(y))
        if v:
            errs.append(f"slot {name} vi phạm {v}")
    # Dòng chữ (<=680) căn giữa trong khung -> mép phải chữ
    text_right = CAPTION_CENTER_X + MAX_LINE_PX / 2
    if text_right > SAFE_RIGHT_LOWER:
        errs.append(f"text right {text_right} > {SAFE_RIGHT_LOWER}")
    return errs


def build_tsx(
    words: list[Word],
    comp_name: str = "WordGlowCaptions",
    highlight: str = DEFAULT_HIGHLIGHT,
    face_box: dict | None = None,
    avoid_boxes: list[dict] | None = None,
) -> tuple[str, list[Page]]:
    if not COMP_RE.match(comp_name):
        raise ValueError(f"Tên component '{comp_name}' phải PascalCase.")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", highlight):
        raise ValueError("--highlight phải dạng #RRGGBB")
    if not words:
        raise ValueError("Không có từ nào trong words-json.")
    pages = paginate(words)
    errs = validate_pages(pages)
    if errs:
        raise RuntimeError("Vi phạm chuẩn phụ đề: " + "; ".join(errs))
    slots_json = json.dumps([{"name": n, "box": slot_box(y)} for n, y in SLOTS], indent=1)
    face = face_box if face_box is not None else DEFAULT_FACE_BOX
    avoid = list(avoid_boxes or [])
    repl = {
        "__COMP__": comp_name,
        "__SAFE_TOP__": str(SAFE_TOP),
        "__SAFE_BOTTOM__": str(SAFE_BOTTOM),
        "__SAFE_LEFT__": str(SAFE_LEFT),
        "__SAFE_RIGHT_UPPER__": str(SAFE_RIGHT_UPPER),
        "__SAFE_RIGHT_LOWER__": str(SAFE_RIGHT_LOWER),
        "__LOWER_SPLIT_Y__": str(LOWER_SPLIT_Y),
        "__PAGES_JSON__": pages_to_json(pages),
        "__SLOTS_JSON__": slots_json,
        "__FACE_JSON__": json.dumps(face),
        "__AVOID_JSON__": json.dumps(avoid),
        "__HIGHLIGHT__": highlight,
        "__FONT_SIZE__": str(FONT_SIZE),
        "__MAX_LINE_PX__": str(MAX_LINE_PX),
    }
    out = TSX_TEMPLATE
    for k in sorted(repl, key=len, reverse=True):
        out = out.replace(k, repl[k])
    return out, pages


# ----------------------------------------------------------------------------
# Self-test
# ----------------------------------------------------------------------------
def _balanced(src: str) -> bool:
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[str] = []
    in_str: str | None = None
    prev = ""
    for ch in src:
        if in_str:
            if ch == in_str and prev != "\\":
                in_str = None
        elif ch in "'\"`":
            in_str = ch
        elif ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            if not stack or stack.pop() != pairs[ch]:
                return False
        prev = ch
    return not stack and in_str is None


def self_test() -> int:
    checks: list[tuple[str, bool]] = []
    sentence = (
        "Chào các chị hôm nay em chia sẻ bí quyết giữ làn da khỏe mạnh rạng rỡ mỗi ngày. "
        "Chỉ cần ba bước đơn giản thôi nhé!"
    ).split()
    t = 0
    remotion_caps = []
    for wd in sentence:
        dur = 180 + 25 * len(wd)
        remotion_caps.append({"text": wd, "startMs": t, "endMs": t + dur, "timestampMs": None, "confidence": None})
        t += dur + 40
    whisper = {"segments": [{"words": [{"word": c["text"], "start": c["startMs"] / 1000, "end": c["endMs"] / 1000}
                                        for c in remotion_caps]}]}

    w1 = normalize_words(remotion_caps)
    w2 = normalize_words(whisper)
    checks.append(("normalize_caption", len(w1) == len(sentence)))
    checks.append(("normalize_whisper", [(w.text, w.start_ms) for w in w1] == [(w.text, w.start_ms) for w in w2]))

    pages = paginate(w1)
    checks.append(("paginate_nonempty", len(pages) >= 3))
    checks.append(("paginate_rules", not validate_pages(pages)))
    checks.append(("all_words_kept", sum(len(p.words) for p in pages) == len(sentence)))
    checks.append(("punct_break", any(p.words[-1].text.endswith(".") for p in pages)))
    checks.append(("page_duration", all(p.end_ms - p.start_ms <= MAX_PAGE_MS + 600 for p in pages)))

    # Face-Safe / Box-Safe + non-overlapping windows
    checks.append(("windows_non_overlap", all(a.vis_end_ms <= b.vis_start_ms for a, b in zip(pages, pages[1:]))))
    name, _ = choose_slot(DEFAULT_FACE_BOX, [])
    checks.append(("face_default_lower", name == "lower"))
    low_face = {"x": 250, "y": 970, "w": 500, "h": 550}
    name, b = choose_slot(low_face, [])
    checks.append(("face_low_moves_up", name == "upper" and not rects_intersect(b, low_face)))
    product = {"x": 200, "y": 1370, "w": 500, "h": 170}
    name, b = choose_slot(DEFAULT_FACE_BOX, [product])
    checks.append(("box_safe_product", name == "mid_lower" and not rects_intersect(b, product)))
    tall_product = {"x": 200, "y": 1180, "w": 500, "h": 360}
    name, b = choose_slot(DEFAULT_FACE_BOX, [tall_product])
    checks.append(("box_safe_mid_center", name == "mid_center" and not rects_intersect(b, tall_product)))
    checks.append(("slots_safe", all(not box_violations(slot_box(y)) for _, y in SLOTS)))

    tmp = Path(__file__).resolve().parent / "_selftest_out"
    try:
        tmp.mkdir(parents=True, exist_ok=True)
        jpath = tmp / "words.json"
        jpath.write_text(json.dumps(remotion_caps, ensure_ascii=False), encoding="utf-8")
        out = tmp / "SelfTestGlow.tsx"
        rc = main(["--words-json", str(jpath), "--out-tsx", str(out), "--comp-name", "SelfTestGlow"])
        src = out.read_text(encoding="utf-8") if out.exists() else ""
        required = ["pickCaptionSlot", "GIỮ MÀU", "spoken", "textShadow", "rightLower: 884",
                    "top: 250", "bottom: 1545", "maxWidth: 680", "export const SelfTestGlow",
                    "Chào", "blur(${blur.toFixed(2)}px)"]
        checks.append(("cli_rc", rc == 0))
        checks.append(("tsx_content", all(r in src for r in required)))
        checks.append(("tsx_no_placeholder", not re.search(r"__[A-Z_]+__", src)))
        checks.append(("tsx_balanced", _balanced(src)))
        try:
            build_tsx(w1, highlight="yellow")
            checks.append(("reject_bad_color", False))
        except ValueError:
            checks.append(("reject_bad_color", True))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    failed = [n for n, ok in checks if not ok]
    for n, ok in checks:
        print(f"  [{'OK' if ok else 'FAIL'}] {n}")
    if failed:
        print("SELF_TEST_FAIL: " + ", ".join(failed))
        return 1
    print("SELF_TEST_OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Sinh component phụ đề từng từ phát sáng giữ màu Face-Safe & Box-Safe 9:16 (V7)."
    )
    ap.add_argument("--words-json", help="File JSON từ (Caption Remotion / Whisper)")
    ap.add_argument("--out-tsx", help="Đường dẫn file .tsx xuất ra")
    ap.add_argument("--comp-name", default=None, help="Tên component (mặc định = tên file .tsx)")
    ap.add_argument("--highlight", default=DEFAULT_HIGHLIGHT, help="Màu nhấn #RRGGBB (mặc định #FFD400)")
    ap.add_argument("--face-box", default=None, help='Hộp mặt JSON, ví dụ \'{"x":300,"y":380,"w":480,"h":560}\'')
    ap.add_argument("--avoid-boxes", default=None, help='Mảng JSON các hộp cần né (sản phẩm/thẻ UI)')
    ap.add_argument("--self-test", action="store_true", help="Chạy kiểm thử nội bộ")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.words_json or not args.out_tsx:
        ap.error("--words-json và --out-tsx là bắt buộc (trừ khi dùng --self-test)")
    out = Path(args.out_tsx)
    comp = args.comp_name or out.stem
    try:
        data = json.loads(Path(args.words_json).read_text(encoding="utf-8-sig"))
        face = json.loads(args.face_box) if args.face_box else None
        avoid = json.loads(args.avoid_boxes) if args.avoid_boxes else None
        tsx, pages = build_tsx(normalize_words(data), comp, args.highlight, face, avoid)
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 2
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(tsx, encoding="utf-8", newline="\n")
    print(f"Đã sinh: {out}  ({len(pages)} trang, {sum(len(p.words) for p in pages)} từ, comp={comp})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
