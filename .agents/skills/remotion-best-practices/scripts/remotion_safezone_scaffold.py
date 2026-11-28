# -*- coding: utf-8 -*-
"""
remotion_safezone_scaffold.py — Công cụ V7 (Remotion Best Practices)

Sinh component Remotion `.tsx` 1080x1920 @ 30fps đã KHÓA CỨNG 5 Vùng Đen Cấm TikTok/Reels:
  1. Đỉnh   Y = 0..248px      -> mọi lớp phủ phải có top    >= 250
  2. Đáy    Y = 1548..1920px  -> mọi lớp phủ phải có bottom <= 1545
  3. Lề trái X = 0..52px      -> left >= 54
  4. Lề phải nửa trên (Y < 860) X = 1026..1080 -> right <= 1024
  5. Cột nút Phải-Dưới (Y >= 860) X = 886..1080 -> right <= 884

Tích hợp sẵn:
  - Bidirectional Blur-Focus: vào blur(18px->0)+scale(0.92->1.0) trong 8f (0.26s),
    ra blur(0->14px)+opacity(1->0) trong 6f (0.20s).
  - Drop-Bounce (overshoot ~6%) + Landing Ripple Ring elip đúng frame chạm đáy.
  - Chữ 5-stop Specular Gradient 2 lớp tách viền (grad-back stroke + grad-front) + Sheen Sweep.

CLI:
  python -X utf8 remotion_safezone_scaffold.py --comp-name HtpmHook --preset luxury-gold --out-dir ./src
  python -X utf8 remotion_safezone_scaffold.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

# ----------------------------------------------------------------------------
# Hằng số khung hình & vùng an toàn (đồng bộ safe_zone_9x16.py)
# ----------------------------------------------------------------------------
WIDTH = 1080
HEIGHT = 1920
FPS = 30
SAFE_TOP = 250
SAFE_BOTTOM = 1545
SAFE_LEFT = 54
SAFE_RIGHT_UPPER = 1024
SAFE_RIGHT_LOWER = 884
LOWER_SPLIT_Y = 860

BLUR_IN_FRAMES = 8   # 0.26s
BLUR_OUT_FRAMES = 6  # 0.20s
BLUR_IN_PX = 18
BLUR_OUT_PX = 14
BOUNCE_OVERSHOOT = 0.06
RIPPLE_FRAMES = 14
RIPPLE_MAX_SCALE = 1.10

PRESETS: dict[str, dict] = {
    "dark-cyber": {
        "label": "Dark Cyber",
        "bg": "radial-gradient(ellipse at 50% 30%, #12233f 0%, #070b16 60%, #03050a 100%)",
        "stops": ["#7CF7FF", "#3FA9FF", "#9B6BFF", "#E66BFF", "#7CF7FF"],
        "stroke": "#020611",
        "card_bg": "rgba(14, 26, 48, 0.78)",
        "card_border": "rgba(124, 247, 255, 0.55)",
        "body_color": "#E6F6FF",
        "ripple": "rgba(124, 247, 255, 0.85)",
        "font_title": "'Montserrat Black', 'Be Vietnam Pro', sans-serif",
        "font_body": "'Be Vietnam Pro', 'Montserrat', sans-serif",
        "title": "BÍ MẬT 3 GIÂY",
        "card": "Dữ liệu thật — Hiệu quả thật",
    },
    "luxury-gold": {
        "label": "Luxury Gold",
        "bg": "radial-gradient(ellipse at 50% 35%, #2a1d0c 0%, #120c05 60%, #070402 100%)",
        "stops": ["#FFF4C2", "#FFD400", "#C8901E", "#FFE58A", "#9A6A12"],
        "stroke": "#1A0F02",
        "card_bg": "rgba(36, 24, 8, 0.80)",
        "card_border": "rgba(255, 212, 0, 0.60)",
        "body_color": "#FFF8E6",
        "ripple": "rgba(255, 212, 0, 0.85)",
        "font_title": "'Playfair Display ExtraBold', 'Fraunces Black', serif",
        "font_body": "'Be Vietnam Pro', 'Montserrat', sans-serif",
        "title": "ĐẲNG CẤP VÀNG",
        "card": "Chuẩn sang trọng — Chuẩn an toàn",
    },
    "pastel-saas": {
        "label": "Pastel SaaS",
        "bg": "radial-gradient(circle at 1px 1px, rgba(90,110,160,0.18) 1.5px, transparent 0) 0 0 / 36px 36px, linear-gradient(180deg, #F7F9FF 0%, #EEF2FF 100%)",
        "stops": ["#FF8FB1", "#B48CFF", "#6FA8FF", "#5EE1C9", "#FF8FB1"],
        "stroke": "#24304F",
        "card_bg": "rgba(255, 255, 255, 0.92)",
        "card_border": "rgba(150, 140, 255, 0.45)",
        "body_color": "#24304F",
        "ripple": "rgba(150, 140, 255, 0.80)",
        "font_title": "'Baloo 2 ExtraBold', 'Be Vietnam Pro', sans-serif",
        "font_body": "'Be Vietnam Pro', 'Montserrat', sans-serif",
        "title": "GỌN NHẸ HƠN",
        "card": "Tự động hoá — Tiết kiệm 80% thời gian",
    },
}


# ----------------------------------------------------------------------------
# Hình học vùng an toàn
# ----------------------------------------------------------------------------
@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h


def safe_right_limit(box: Box) -> int:
    """Mép phải tối đa: nếu bất kỳ phần nào của box chạm Y >= 860 thì giới hạn 884."""
    return SAFE_RIGHT_LOWER if box.bottom > LOWER_SPLIT_Y else SAFE_RIGHT_UPPER


def box_violations(box: Box) -> list[str]:
    errs: list[str] = []
    if box.y < SAFE_TOP:
        errs.append(f"top {box.y:.1f} < {SAFE_TOP}")
    if box.bottom > SAFE_BOTTOM:
        errs.append(f"bottom {box.bottom:.1f} > {SAFE_BOTTOM}")
    if box.x < SAFE_LEFT:
        errs.append(f"left {box.x:.1f} < {SAFE_LEFT}")
    lim = safe_right_limit(box)
    if box.right > lim:
        errs.append(f"right {box.right:.1f} > {lim}")
    return errs


def clamp_box(box: Box) -> Box:
    """Kéo box vào vùng trắng an toàn (giữ kích thước nếu vừa, co lại nếu quá to)."""
    w = min(box.w, SAFE_RIGHT_UPPER - SAFE_LEFT)
    h = min(box.h, SAFE_BOTTOM - SAFE_TOP)
    y = min(max(box.y, SAFE_TOP), SAFE_BOTTOM - h)
    lim = SAFE_RIGHT_LOWER if y + h > LOWER_SPLIT_Y else SAFE_RIGHT_UPPER
    w = min(w, lim - SAFE_LEFT)
    x = min(max(box.x, SAFE_LEFT), lim - w)
    return Box(x, y, w, h)


# Bố cục mặc định (đã kiểm định) — Title nửa trên (chừa biên blur 18px), Card nửa dưới, chân sub.
LAYOUT = {
    "title": Box(74, 300, 932, 260),        # 74..1006 (+blur 18px => 56..1024), 300..560
    "card": Box(104, 900, 730, 280),        # 104..834, 900..1180 (nửa dưới)
    "footer": Box(104, 1380, 730, 150),     # 104..834, 1380..1530
}
CARD_DROP_PX = 120  # card rơi từ y-120


def layout_extents() -> dict[str, Box]:
    """Tất cả biên mở rộng do chuyển động — phải nằm trọn vùng an toàn."""
    card = LAYOUT["card"]
    ext = dict(LAYOUT)
    ext["card_drop_start"] = Box(card.x, card.y - CARD_DROP_PX, card.w, card.h)
    ext["card_overshoot"] = Box(card.x, card.y + CARD_DROP_PX * BOUNCE_OVERSHOOT, card.w, card.h)
    ring_w = card.w * 0.9 * RIPPLE_MAX_SCALE
    ring_h = 40 * RIPPLE_MAX_SCALE
    cx = card.x + card.w / 2
    ext["ripple_ring_max"] = Box(cx - ring_w / 2, card.bottom - ring_h / 2, ring_w, ring_h)
    title = LAYOUT["title"]
    ext["title_blur_halo"] = Box(
        title.x - BLUR_IN_PX,
        title.y - BLUR_IN_PX,
        title.w + 2 * BLUR_IN_PX,
        title.h + 2 * BLUR_IN_PX,
    )
    return ext


# ----------------------------------------------------------------------------
# Template TSX (dùng placeholder __X__ để tránh xung đột ngoặc nhọn)
# ----------------------------------------------------------------------------
TSX_TEMPLATE = r'''/**
 * __COMP__.tsx — Sinh tự động bởi remotion_safezone_scaffold.py (Công cụ V7)
 * Preset: __PRESET_LABEL__ · 1080x1920 @ 30fps · Khóa cứng 5 Vùng Đen Cấm TikTok/Reels
 *   Đỉnh Y<250 · Đáy Y>1545 · Trái X<54 · Phải-trên X>1024 (Y<860) · Cột nút X>884 (Y>=860)
 *
 * Đăng ký trong Root.tsx:
 *   import {__COMP__, __COMP__Config} from './__COMP__';
 *   <Composition id="__COMP__" component={__COMP__} {...__COMP__Config} />
 */
import React from 'react';
import {
  AbsoluteFill,
  Easing,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

// ---------------------------------------------------------------- Safe Zone
export const SAFE = {
  width: 1080,
  height: 1920,
  fps: 30,
  top: __SAFE_TOP__,
  bottom: __SAFE_BOTTOM__,
  left: __SAFE_LEFT__,
  rightUpper: __SAFE_RIGHT_UPPER__,
  rightLower: __SAFE_RIGHT_LOWER__,
  lowerSplitY: __LOWER_SPLIT_Y__,
} as const;

export type Box = {x: number; y: number; w: number; h: number};

/** Kéo mọi box vào vùng trắng an toàn: Y∈[250..1545], khi chạm Y>=860 thì X∈[54..884]. */
export const clampToSafe = (b: Box): Box => {
  const w0 = Math.min(b.w, SAFE.rightUpper - SAFE.left);
  const h = Math.min(b.h, SAFE.bottom - SAFE.top);
  const y = Math.min(Math.max(b.y, SAFE.top), SAFE.bottom - h);
  const lim = y + h > SAFE.lowerSplitY ? SAFE.rightLower : SAFE.rightUpper;
  const w = Math.min(w0, lim - SAFE.left);
  const x = Math.min(Math.max(b.x, SAFE.left), lim - w);
  return {x, y, w, h};
};

export const isSafe = (b: Box): boolean => {
  const lim = b.y + b.h > SAFE.lowerSplitY ? SAFE.rightLower : SAFE.rightUpper;
  return b.y >= SAFE.top && b.y + b.h <= SAFE.bottom && b.x >= SAFE.left && b.x + b.w <= lim;
};

const boxStyle = (b: Box): React.CSSProperties => {
  const s = clampToSafe(b);
  return {position: 'absolute', left: s.x, top: s.y, width: s.w, height: s.h};
};

// ---------------------------------------------------------------- Preset
const THEME = __THEME_JSON__ as const;

export const LAYOUT: Record<'title' | 'card' | 'footer', Box> = __LAYOUT_JSON__;

// ------------------------------------------- Bidirectional Blur-Focus (18px -> 0)
/**
 * Vào: blur(18px->0) + scale(0.92->1.0) trong 8 frame (0.26s).
 * Ra : blur(0->14px) + opacity(1->0) trong 6 frame (0.20s). Không bao giờ bật/tắt thô.
 */
export const useBlurFocus = (inFrame: number, outFrame: number): React.CSSProperties => {
  const frame = useCurrentFrame();
  const ease = Easing.bezier(0.22, 1, 0.36, 1);
  const tIn = interpolate(frame, [inFrame, inFrame + __BLUR_IN_FRAMES__], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: ease,
  });
  const tOut = interpolate(frame, [outFrame, outFrame + __BLUR_OUT_FRAMES__], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.in(Easing.cubic),
  });
  const blur = (1 - tIn) * __BLUR_IN_PX__ + tOut * __BLUR_OUT_PX__;
  const scale = 0.92 + 0.08 * tIn;
  const opacity = tIn * (1 - tOut);
  return {
    filter: `blur(${blur.toFixed(2)}px)`,
    transform: `scale(${scale.toFixed(4)})`,
    opacity,
    willChange: 'filter, transform, opacity',
  };
};

// ------------------------------------------- Drop-Bounce + Landing Ripple Ring
/**
 * Thẻ rơi từ trên xuống (dropPx) với spring overshoot ~6%, trả về frame chạm đáy
 * để bung vòng sóng elip đúng frame chạm.
 */
export const useDropBounce = (startFrame: number, dropPx = __CARD_DROP_PX__) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  // zeta ≈ 0.667 -> overshoot tự nhiên ~5.98% (không cắt đỉnh phẳng), chạm đáy ở ~7/30s
  const p = spring({
    frame: frame - startFrame,
    fps,
    config: {damping: 16.5, stiffness: 170, mass: 0.9},
  });
  const pc = Math.min(p, 1 + __OVERSHOOT__);
  const translateY = (pc - 1) * dropPx;
  const opacity = interpolate(frame - startFrame, [0, 5], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const landFrame = startFrame + Math.round(fps * (7 / 30));
  return {style: {transform: `translateY(${translateY.toFixed(2)}px)`, opacity}, opacity, landFrame};
};

export const LandingRipple: React.FC<{landFrame: number; anchor: Box; color?: string}> = ({
  landFrame,
  anchor,
  color = THEME.ripple,
}) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame, [landFrame, landFrame + __RIPPLE_FRAMES__], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });
  if (frame < landFrame || t >= 1) return null;
  const baseW = anchor.w * 0.9;
  const baseH = 40;
  const scale = 0.3 + (__RIPPLE_MAX_SCALE__ - 0.3) * t;
  return (
    <div
      style={{
        position: 'absolute',
        left: anchor.x + anchor.w / 2 - baseW / 2,
        top: anchor.y + anchor.h - baseH / 2,
        width: baseW,
        height: baseH,
        borderRadius: '50%',
        border: `2px solid ${color}`,
        boxShadow: `0 0 18px ${color}`,
        transform: `scale(${scale.toFixed(3)})`,
        opacity: 0.85 * (1 - t),
        pointerEvents: 'none',
      }}
    />
  );
};

// ------------------------------------------- 5-stop Specular Gradient Text
/**
 * 2 lớp tách viền: .grad-back (chỉ viền + bóng) nằm dưới, .grad-front (gradient 5 điểm dừng)
 * đè lên -> viền không bao giờ ăn lẹm màu gradient. Thêm Specular Sheen Sweep quét ánh kim.
 */
export const SpecularGradientText: React.FC<{
  text: string;
  fontSize: number;
  sweepStart?: number;
  sweepFrames?: number;
  fontFamily?: string;
}> = ({text, fontSize, sweepStart = 10, sweepFrames = 24, fontFamily = THEME.fontTitle}) => {
  const frame = useCurrentFrame();
  const sweep = interpolate(frame, [sweepStart, sweepStart + sweepFrames], [120, -20], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.inOut(Easing.quad),
  });
  const [s0, s1, s2, s3, s4] = THEME.stops;
  const common: React.CSSProperties = {
    position: 'absolute',
    inset: 0,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    textAlign: 'center',
    fontFamily,
    fontSize,
    fontWeight: 900,
    lineHeight: 1.12,
    letterSpacing: '0.01em',
    padding: '0.18em 0.1em', // chừa chỗ cho dấu tiếng Việt, không cắt dấu
    whiteSpace: 'pre-wrap',
  };
  return (
    <div style={{position: 'relative', width: '100%', height: '100%'}}>
      <div
        className="grad-back"
        style={{
          ...common,
          color: THEME.stroke,
          WebkitTextStroke: `${Math.round(fontSize * 0.12)}px ${THEME.stroke}`,
          textShadow: `0 ${Math.round(fontSize * 0.06)}px ${Math.round(fontSize * 0.18)}px rgba(0,0,0,0.55)`,
        }}
      >
        {text}
      </div>
      <div
        className="grad-front"
        style={{
          ...common,
          backgroundImage: `linear-gradient(178deg, ${s0} 0%, ${s1} 28%, ${s2} 52%, ${s3} 74%, ${s4} 100%)`,
          WebkitBackgroundClip: 'text',
          backgroundClip: 'text',
          color: 'transparent',
        }}
      >
        {text}
      </div>
      <div
        className="grad-sheen"
        style={{
          ...common,
          backgroundImage:
            'linear-gradient(105deg, rgba(255,255,255,0) 40%, rgba(255,255,255,0.9) 50%, rgba(255,255,255,0) 60%)',
          backgroundSize: '250% 100%',
          backgroundPosition: `${sweep}% 0%`,
          WebkitBackgroundClip: 'text',
          backgroundClip: 'text',
          color: 'transparent',
          mixBlendMode: 'screen',
        }}
      >
        {text}
      </div>
    </div>
  );
};

// ------------------------------------------- Debug overlay vùng cấm
export const SafeZoneDebug: React.FC = () => {
  const red = 'rgba(255,0,60,0.28)';
  const zones: Box[] = [
    {x: 0, y: 0, w: SAFE.width, h: SAFE.top},
    {x: 0, y: SAFE.bottom, w: SAFE.width, h: SAFE.height - SAFE.bottom},
    {x: 0, y: SAFE.top, w: SAFE.left, h: SAFE.bottom - SAFE.top},
    {x: SAFE.rightUpper, y: SAFE.top, w: SAFE.width - SAFE.rightUpper, h: SAFE.lowerSplitY - SAFE.top},
    {x: SAFE.rightLower, y: SAFE.lowerSplitY, w: SAFE.width - SAFE.rightLower, h: SAFE.bottom - SAFE.lowerSplitY},
  ];
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      {zones.map((z, i) => (
        <div key={i} style={{position: 'absolute', left: z.x, top: z.y, width: z.w, height: z.h, background: red}} />
      ))}
    </AbsoluteFill>
  );
};

// ------------------------------------------- Composition
export type __COMP__Props = {
  title?: string;
  cardText?: string;
  footerText?: string;
  showSafeZone?: boolean;
};

export const __COMP__Config = {
  width: 1080,
  height: 1920,
  fps: 30,
  durationInFrames: __DURATION__,
  defaultProps: {
    title: __TITLE_JSON__,
    cardText: __CARD_JSON__,
    footerText: 'Vùng an toàn 9:16 · TikTok × Reels',
    showSafeZone: false,
  } satisfies __COMP__Props,
};

export const __COMP__: React.FC<__COMP__Props> = ({
  title = __TITLE_JSON__,
  cardText = __CARD_JSON__,
  footerText = 'Vùng an toàn 9:16 · TikTok × Reels',
  showSafeZone = false,
}) => {
  const {durationInFrames} = useVideoConfig();
  const outAt = durationInFrames - __BLUR_OUT_FRAMES__ - 2;
  const titleFx = useBlurFocus(4, outAt);
  const footerFx = useBlurFocus(30, outAt);
  const drop = useDropBounce(18);
  const cardFx = useBlurFocus(18, outAt);

  return (
    <AbsoluteFill style={{background: THEME.bg, overflow: 'hidden'}}>
      <div style={{...boxStyle(LAYOUT.title), ...titleFx}}>
        <SpecularGradientText text={title} fontSize={118} sweepStart={14} />
      </div>

      <LandingRipple landFrame={drop.landFrame} anchor={clampToSafe(LAYOUT.card)} />
      <div
        style={{
          ...boxStyle(LAYOUT.card),
          ...drop.style,
          opacity: Math.min(drop.opacity, Number(cardFx.opacity ?? 1)),
        }}
      >
        <div
          style={{
            width: '100%',
            height: '100%',
            borderRadius: 36,
            background: THEME.cardBg,
            border: `2px solid ${THEME.cardBorder}`,
            boxShadow: '0 24px 60px rgba(0,0,0,0.35)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '0 44px',
            textAlign: 'center',
            fontFamily: THEME.fontBody,
            fontWeight: 800,
            fontSize: 54,
            lineHeight: 1.25,
            color: THEME.bodyColor,
            filter: cardFx.filter,
          }}
        >
          {cardText}
        </div>
      </div>

      <div
        style={{
          ...boxStyle(LAYOUT.footer),
          ...footerFx,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          textAlign: 'center',
          fontFamily: THEME.fontBody,
          fontWeight: 700,
          fontSize: 40,
          color: THEME.bodyColor,
        }}
      >
        {footerText}
      </div>

      {showSafeZone ? <SafeZoneDebug /> : null}
    </AbsoluteFill>
  );
};

export default __COMP__;
'''


def _theme_json(preset: dict) -> str:
    theme = {
        "bg": preset["bg"],
        "stops": preset["stops"],
        "stroke": preset["stroke"],
        "cardBg": preset["card_bg"],
        "cardBorder": preset["card_border"],
        "bodyColor": preset["body_color"],
        "ripple": preset["ripple"],
        "fontTitle": preset["font_title"],
        "fontBody": preset["font_body"],
    }
    return json.dumps(theme, ensure_ascii=False, indent=2)


def _layout_json() -> str:
    return json.dumps(
        {k: {"x": b.x, "y": b.y, "w": b.w, "h": b.h} for k, b in LAYOUT.items()},
        indent=2,
    )


COMP_RE = re.compile(r"^[A-Z][A-Za-z0-9]{1,63}$")


def validate_comp_name(name: str) -> str:
    if not COMP_RE.match(name):
        raise ValueError(
            f"--comp-name '{name}' không hợp lệ: phải PascalCase, bắt đầu bằng chữ hoa, chỉ A-Z a-z 0-9."
        )
    return name


def validate_layout() -> list[str]:
    errs: list[str] = []
    for key, box in layout_extents().items():
        for e in box_violations(box):
            errs.append(f"{key}: {e}")
    return errs


def render_tsx(comp_name: str, preset_key: str, duration_frames: int = 150) -> str:
    validate_comp_name(comp_name)
    if preset_key not in PRESETS:
        raise ValueError(f"Preset '{preset_key}' không tồn tại. Chọn: {', '.join(PRESETS)}")
    errs = validate_layout()
    if errs:
        raise RuntimeError("Bố cục vi phạm vùng an toàn: " + "; ".join(errs))
    p = PRESETS[preset_key]
    repl = {
        "__COMP__": comp_name,
        "__PRESET_LABEL__": p["label"],
        "__SAFE_TOP__": str(SAFE_TOP),
        "__SAFE_BOTTOM__": str(SAFE_BOTTOM),
        "__SAFE_LEFT__": str(SAFE_LEFT),
        "__SAFE_RIGHT_UPPER__": str(SAFE_RIGHT_UPPER),
        "__SAFE_RIGHT_LOWER__": str(SAFE_RIGHT_LOWER),
        "__LOWER_SPLIT_Y__": str(LOWER_SPLIT_Y),
        "__THEME_JSON__": _theme_json(p),
        "__LAYOUT_JSON__": _layout_json(),
        "__BLUR_IN_FRAMES__": str(BLUR_IN_FRAMES),
        "__BLUR_OUT_FRAMES__": str(BLUR_OUT_FRAMES),
        "__BLUR_IN_PX__": str(BLUR_IN_PX),
        "__BLUR_OUT_PX__": str(BLUR_OUT_PX),
        "__CARD_DROP_PX__": str(CARD_DROP_PX),
        "__OVERSHOOT__": str(BOUNCE_OVERSHOOT),
        "__RIPPLE_FRAMES__": str(RIPPLE_FRAMES),
        "__RIPPLE_MAX_SCALE__": str(RIPPLE_MAX_SCALE),
        "__DURATION__": str(int(duration_frames)),
        "__TITLE_JSON__": json.dumps(p["title"], ensure_ascii=False),
        "__CARD_JSON__": json.dumps(p["card"], ensure_ascii=False),
    }
    out = TSX_TEMPLATE
    # Thay placeholder dài trước để tránh __COMP__ đè lên __COMP__Props... (không xung đột vì giữ hậu tố)
    for k in sorted(repl, key=len, reverse=True):
        out = out.replace(k, repl[k])
    return out


def write_component(comp_name: str, preset_key: str, out_dir: Path, duration_frames: int = 150) -> Path:
    tsx = render_tsx(comp_name, preset_key, duration_frames)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{comp_name}.tsx"
    path.write_text(tsx, encoding="utf-8", newline="\n")
    return path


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

    # 1. Bố cục + mọi biên chuyển động nằm trong vùng an toàn
    checks.append(("layout_safe", not validate_layout()))

    # 2. clamp_box đưa box vi phạm về an toàn
    bad = [
        Box(0, 0, 1080, 300),
        Box(900, 1500, 300, 200),
        Box(40, 840, 1000, 100),
        Box(-50, 2000, 50, 50),
    ]
    checks.append(("clamp_box", all(not box_violations(clamp_box(b)) for b in bad)))
    checks.append(("detect_violation", bool(box_violations(Box(800, 1000, 200, 100)))))
    checks.append(("upper_right_ok", not box_violations(Box(54, 300, 970, 200))))

    # 3. Tên composition
    try:
        validate_comp_name("bad-name")
        checks.append(("reject_bad_name", False))
    except ValueError:
        checks.append(("reject_bad_name", True))

    # 4. Sinh file cho cả 3 preset vào thư mục tạm trong chính skill
    tmp = Path(__file__).resolve().parent / "_selftest_out"
    try:
        required = [
            "clampToSafe",
            "useBlurFocus",
            "blur(${blur.toFixed(2)}px)",
            "useDropBounce",
            "LandingRipple",
            "SpecularGradientText",
            "grad-back",
            "grad-front",
            "grad-sheen",
            "width: 1080",
            "height: 1920",
            "fps: 30",
            "rightLower: 884",
            "top: 250",
            "bottom: 1545",
        ]
        for i, key in enumerate(PRESETS):
            name = f"SelfTest{i}Comp"
            path = write_component(name, key, tmp)
            src = path.read_text(encoding="utf-8")
            ok = (
                all(r in src for r in required)
                and "__" + "COMP__" not in src
                and not re.search(r"__[A-Z_]+__", src)
                and _balanced(src)
                and src.count("linear-gradient(178deg") == 1
                and len(PRESETS[key]["stops"]) == 5
                and f"export const {name}: React.FC<{name}Props>" in src
            )
            checks.append((f"tsx_{key}", ok))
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
        description="Sinh component Remotion 1080x1920@30fps khóa cứng vùng an toàn TikTok/Reels (V7)."
    )
    ap.add_argument("--comp-name", help="Tên component PascalCase, ví dụ HtpmHook")
    ap.add_argument("--preset", choices=sorted(PRESETS), default="luxury-gold")
    ap.add_argument("--out-dir", default=".", help="Thư mục xuất file .tsx (ví dụ ./src)")
    ap.add_argument("--duration", type=int, default=150, help="Số frame (mặc định 150 = 5s @30fps)")
    ap.add_argument("--self-test", action="store_true", help="Chạy kiểm thử nội bộ")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.comp_name:
        ap.error("--comp-name là bắt buộc (trừ khi dùng --self-test)")
    try:
        path = write_component(args.comp_name, args.preset, Path(args.out_dir), args.duration)
    except (ValueError, RuntimeError) as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 2
    print(f"Đã sinh: {path}  (preset={args.preset}, 1080x1920@30fps, {args.duration}f)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
