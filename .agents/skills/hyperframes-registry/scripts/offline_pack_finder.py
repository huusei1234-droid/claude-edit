#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
offline_pack_finder.py — Tra cứu nhanh Top-N hiệu ứng trong kho Offline 448 HyperFrames
(Final Cut / Apple Motion / Three.js / Apple Liquid Glass / Shaders / AE SaaS UI / Charts)
cho từng cảnh TVC / Talking-Head — KHÔNG CẦN MẠNG, không cần `npx hyperframes catalog`.

Nguồn dữ liệu (tự động dự phòng 3 tầng):
  1. Kho thật `fcp_hyperframes_pack/` (fcp_pack_manifest.json, hoặc quét registry_metadata/*.json).
  2. Ảnh chụp danh mục `offline_pack_catalog_snapshot.json` nằm cạnh script (đủ 448 mục).
  3. Danh mục chuẩn nhúng sẵn (~70 hiệu ứng tinh tuyển, đủ 9 nhóm) khi máy chưa tải pack.

Ví dụ:
  python -X utf8 offline_pack_finder.py --query "chữ vàng hiện mờ dần sang trọng"
  python -X utf8 offline_pack_finder.py --scene hook --orientation vertical --top 5
  python -X utf8 offline_pack_finder.py --query "kính lỏng apple" --category 02 --json
  python -X utf8 offline_pack_finder.py --list-categories
  python -X utf8 offline_pack_finder.py --self-test
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:  # pragma: no cover
        pass

SCRIPT_DIR = Path(__file__).resolve().parent
SNAPSHOT_FILE = SCRIPT_DIR / "offline_pack_catalog_snapshot.json"
PACK_REL = Path("BO_KIEN_THUC_TVC_AI_PORTABLE") / "03_TAI_NGUYEN_DUNG_CHUNG" / "fcp_hyperframes_pack"

PACK_CANDIDATES = [
    Path(r"C:\AI\full studio") / PACK_REL,
    Path(r"D:\AI\full studio") / PACK_REL,
    Path(r"Z:\Drive của tôi\AI_Full_Studio\02_Kien_Thuc_Va_Quy_Chuan") / PACK_REL,
    Path(r"Z:\Máy tính khác\My Computer\Document HT Media\TLH\Edit")
    / "05_Hiệu Ứng Chữ & Chuyển Cảnh Final Cut (HyperFrames)",
]
# skills/hyperframes-registry/scripts -> <root>/BO_KIEN_THUC...
for _up in (3, 4):
    try:
        PACK_CANDIDATES.append(SCRIPT_DIR.parents[_up] / PACK_REL)
    except IndexError:
        pass

# --------------------------------------------------------------------------------------
# 9 nhóm chuẩn của kho
# --------------------------------------------------------------------------------------
CATEGORIES: dict[str, dict] = {
    "01_Transitions_Chuyen_Canh": {
        "vi": "Chuyển cảnh điện ảnh & Shader (Final Cut / MotionVFX)",
        "alias": ["01", "transition", "transitions", "chuyen canh", "chuyen-canh", "wipe", "fcp"],
    },
    "02_Liquid_Glass_Apple": {
        "vi": "Apple Liquid Glass (iOS 26 / macOS Tahoe)",
        "alias": ["02", "glass", "liquid", "liquid glass", "apple", "kinh", "kinh long"],
    },
    "03_Typography_Chu_Va_Subtitles": {
        "vi": "Typography, chữ động & phụ đề",
        "alias": ["03", "typography", "text", "chu", "phu de", "subtitle", "caption", "title"],
    },
    "04_Lower_Thirds_Va_Callouts": {
        "vi": "Lower-Thirds, thẻ tên & Callouts",
        "alias": ["04", "lower third", "lower-third", "lt", "callout", "the ten", "name"],
    },
    "05_Camera_Light_Leaks_Overlays": {
        "vi": "Camera move, Light Leaks & Overlays",
        "alias": ["05", "camera", "overlay", "light leak", "lens", "anh sang", "grain"],
    },
    "06_3D_ThreeJS_Spatial_Orbits": {
        "vi": "3D Three.js, Orbit & Vision Pro",
        "alias": ["06", "3d", "three", "threejs", "orbit", "vision", "xoay 3d"],
    },
    "07_Shaders_Orbs_Particles_VFX": {
        "vi": "Shaders WebGL/WebGPU, Orbs & Particles",
        "alias": ["07", "shader", "shaders", "orb", "particles", "vfx", "hat", "nen"],
    },
    "08_AfterEffects_SaaS_UI_Motion": {
        "vi": "After Effects SaaS UI & Motion primitives",
        "alias": ["08", "ae", "after effects", "saas", "ui", "motion", "cursor", "app"],
    },
    "09_Charts_Counters_Maps_Data": {
        "vi": "Biểu đồ, bộ đếm số, bản đồ & dữ liệu",
        "alias": ["09", "chart", "charts", "data", "map", "counter", "bieu do", "ban do", "so lieu"],
    },
}

# --------------------------------------------------------------------------------------
# Từ điển Việt -> Anh (khóa đã bỏ dấu, viết thường). Catalog được index bằng tiếng Anh.
# --------------------------------------------------------------------------------------
VI_EN: dict[str, list[str]] = {
    "chuyen canh": ["transition", "wipe", "cut"],
    "chuyen": ["transition"],
    "cat canh": ["cut", "match-cut"],
    "lia": ["whip", "pan"],
    "lia mau": ["whip", "pan"],
    "phong to": ["zoom", "push-in"],
    "thu phong": ["zoom"],
    "zoom": ["zoom"],
    "mo net": ["blur", "focus", "resolve"],
    "mo dan": ["fade", "blur"],
    "mo": ["blur", "fade"],
    "net": ["focus", "sharp"],
    "chu": ["text", "title", "type", "letters", "typography"],
    "tieu de": ["title", "headline", "titlecard"],
    "phu de": ["caption", "subtitle", "karaoke"],
    "karaoke": ["karaoke", "caption", "pill"],
    "go chu": ["typewriter", "typing", "typed"],
    "danh may": ["typewriter", "typing"],
    "chu vang": ["gold", "shimmer", "sheen", "title"],
    "vang": ["gold", "shimmer", "light"],
    "anh kim": ["shimmer", "sheen", "gloss", "metal", "chrome"],
    "quet sang": ["shimmer", "sweep", "gloss", "light"],
    "lap lanh": ["shimmer", "sparkle", "particle", "glitter"],
    "sang trong": ["elegant", "calm", "premium", "glass", "soft"],
    "cao cap": ["premium", "elegant", "glass"],
    "kinh": ["glass"],
    "kinh long": ["liquid", "glass"],
    "trong suot": ["glass", "frost"],
    "suong": ["frost", "fog"],
    "giot nuoc": ["water", "ripple", "liquid"],
    "nuoc": ["water", "ripple", "liquid"],
    "song": ["wave", "ripple", "sine"],
    "hat": ["particle", "particles"],
    "bui vang": ["particle", "gold", "dust", "light"],
    "bui": ["particle", "dust", "grain"],
    "anh sang": ["light", "leak", "flare", "godrays"],
    "loe sang": ["flare", "lens"],
    "tia nang": ["godrays", "light", "sun"],
    "nang": ["sun", "light"],
    "hat phim": ["grain", "film"],
    "nen": ["background", "gradient"],
    "nen dong": ["background", "gradient", "mesh"],
    "cau": ["orb", "sphere"],
    "qua cau": ["orb", "chrome"],
    "3d": ["3d", "three", "three-js", "orbit"],
    "xoay": ["turntable", "orbit", "rotate", "carousel", "spin"],
    "xoay vong": ["orbit", "carousel", "circle"],
    "quay": ["turntable", "rotate", "camera"],
    "san pham": ["product", "showcase", "turntable", "device"],
    "hop": ["product", "box", "cuboid"],
    "lo": ["product", "bottle"],
    "dien thoai": ["iphone", "device", "phone", "mock-ui"],
    "may tinh": ["browser", "device", "macos"],
    "ung dung": ["app", "ui", "mock-ui"],
    "giao dien": ["ui", "mock-ui", "app"],
    "thanh phan": ["ingredient", "particle", "exploded", "stack"],
    "cong dung": ["specs", "list", "checklist", "callout"],
    "loi ich": ["checklist", "specs", "list", "callout"],
    "danh sach": ["list", "checklist", "stack"],
    "dau tich": ["check", "checklist", "success"],
    "the ten": ["lower-third", "name", "kicker"],
    "ten": ["name", "lower-third"],
    "chuyen gia": ["lower-third", "name", "testimonial"],
    "bac si": ["lower-third", "name", "testimonial"],
    "duoc si": ["lower-third", "name", "testimonial"],
    "chu thich": ["callout", "annotate", "arrow", "label"],
    "mui ten": ["arrow", "pointer"],
    "khoanh tron": ["circle", "callout", "pointer"],
    "gach chan": ["underline", "marker"],
    "to sang": ["highlight", "marker"],
    "nhan manh": ["emphasis", "highlight", "slam"],
    "dap": ["slam", "impact"],
    "bieu do": ["chart", "graph", "bar", "data"],
    "so lieu": ["data", "chart", "count", "stat"],
    "dem so": ["count", "counter", "number", "count-up"],
    "con so": ["number", "count", "stat"],
    "phan tram": ["progress", "ring", "stat", "percent"],
    "tien": ["money", "count"],
    "gia": ["price", "money", "count", "badge"],
    "uu dai": ["badge", "cta", "pop", "price"],
    "khuyen mai": ["badge", "cta", "pop"],
    "ban do": ["map", "world", "flight"],
    "danh gia": ["testimonial", "review", "star", "rating", "social-proof"],
    "sao": ["star", "rating", "starfield"],
    "khach hang": ["testimonial", "social-proof", "review"],
    "phan hoi": ["testimonial", "comment", "chat"],
    "binh luan": ["comment", "chat", "message"],
    "tin nhan": ["message", "chat", "notification"],
    "thong bao": ["notification", "pop"],
    "logo": ["logo", "brand", "wordmark", "sting", "outro"],
    "thuong hieu": ["brand", "logo", "lockup", "wordmark"],
    "ket": ["outro", "close", "cta", "end"],
    "ket thuc": ["outro", "close", "end", "cta"],
    "keu goi": ["cta", "close"],
    "mo dau": ["intro", "hook", "headline", "title"],
    "hook": ["hook", "headline", "slam", "title"],
    "truoc sau": ["before", "after", "wipe", "comparison", "split"],
    "so sanh": ["comparison", "split", "before", "after"],
    "chia doi": ["split", "comparison"],
    "rung": ["shake", "camera"],
    "may quay": ["camera", "dolly", "push-in"],
    "day vao": ["push-in", "zoom", "dolly"],
    "keo ra": ["pull-back", "unzoom"],
    "loi": ["glitch", "rgb"],
    "nhieu": ["glitch", "noise", "grain"],
    "giay": ["paper", "torn", "collage"],
    "but": ["handwritten", "hw", "ink", "scribble", "marker"],
    "viet tay": ["handwritten", "hw", "write", "scribble"],
    "muc": ["ink", "bleed"],
    "neon": ["neon", "glow"],
    "phat sang": ["glow", "neon", "light"],
    "bang": ["frost", "glass"],
    "kim loai": ["metal", "chrome", "liquid-metal"],
    "vu tru": ["galaxy", "nebula", "starfield", "cosmic"],
    "the": ["card"],
    "the bai": ["card", "stack", "carousel"],
    "nhip": ["beat", "pulse"],
    "nhac": ["beat", "waveform", "pulse"],
    "am thanh": ["waveform", "audio"],
    "con tro": ["cursor"],
    "cham": ["tap", "touch", "press"],
    "spa": ["calm", "soft", "water", "glass"],
    "salon": ["elegant", "shimmer"],
    "bat dong san": ["map", "camera", "push-in", "3d"],
    "nha": ["camera", "3d"],
}

STOPWORDS = {
    "va", "cho", "cua", "voi", "la", "mot", "cac", "nhung", "trong", "khi", "the", "a", "an",
    "and", "of", "for", "with", "to", "in", "on", "canh", "hieu", "ung", "effect", "kieu", "dang",
}

# --------------------------------------------------------------------------------------
# Preset cảnh TVC / Talking-Head
# --------------------------------------------------------------------------------------
SCENE_PRESETS: dict[str, dict] = {
    "hook": {"vi": "Hook 3s mở màn (chữ đập, flash, tiêu đề lớn)",
             "q": "hook headline slam kinetic title flash impact intro",
             "boost": ["03_Typography_Chu_Va_Subtitles", "01_Transitions_Chuyen_Canh"]},
    "product": {"vi": "Giới thiệu sản phẩm / hộp / lọ (xoay 3D, showcase)",
                "q": "product showcase turntable device 3d reveal hero",
                "boost": ["06_3D_ThreeJS_Spatial_Orbits", "02_Liquid_Glass_Apple"]},
    "usp": {"vi": "USP / công dụng / danh sách lợi ích",
            "q": "specs list checklist callout highlight stagger card",
            "boost": ["04_Lower_Thirds_Va_Callouts", "08_AfterEffects_SaaS_UI_Motion"]},
    "ingredient": {"vi": "Thành phần / thế giới nguyên liệu (hạt, tách lớp)",
                   "q": "particle exploded stack ingredient orb liquid reveal",
                   "boost": ["07_Shaders_Orbs_Particles_VFX", "06_3D_ThreeJS_Spatial_Orbits"]},
    "expert": {"vi": "Thẻ tên Chuyên gia / Dược sĩ / Bác sĩ",
               "q": "lower-third name kicker clean bar soft pill",
               "boost": ["04_Lower_Thirds_Va_Callouts"]},
    "subtitle": {"vi": "Phụ đề Talking-Head / karaoke từng từ",
                 "q": "caption karaoke highlight pill word subtitle",
                 "boost": ["03_Typography_Chu_Va_Subtitles"]},
    "data": {"vi": "Số liệu / đếm số / biểu đồ / phần trăm",
             "q": "count-up counter number chart progress ring stat data",
             "boost": ["09_Charts_Counters_Maps_Data", "04_Lower_Thirds_Va_Callouts"]},
    "testimonial": {"vi": "Đánh giá khách hàng / social proof",
                    "q": "testimonial review social-proof star rating comment card",
                    "boost": ["08_AfterEffects_SaaS_UI_Motion", "05_Camera_Light_Leaks_Overlays"]},
    "before-after": {"vi": "So sánh Trước – Sau",
                     "q": "before after wipe comparison split reveal",
                     "boost": ["01_Transitions_Chuyen_Canh", "08_AfterEffects_SaaS_UI_Motion"]},
    "transition": {"vi": "Chuyển phân đoạn lớn (whip-pan, zoom, light leak)",
                   "q": "transition whip pan zoom light leak dissolve blur",
                   "boost": ["01_Transitions_Chuyen_Canh"]},
    "ambient": {"vi": "Nền sang trọng / bụi vàng / ánh sáng",
                "q": "background gradient light leak godrays flare particle glow",
                "boost": ["07_Shaders_Orbs_Particles_VFX", "05_Camera_Light_Leaks_Overlays"]},
    "glass": {"vi": "Thẻ kính Apple Liquid Glass cao cấp",
              "q": "liquid glass frost widget notification hero",
              "boost": ["02_Liquid_Glass_Apple"]},
    "cta": {"vi": "Kêu gọi hành động / ưu đãi / hotline",
            "q": "cta close badge pop lockup button offer",
            "boost": ["08_AfterEffects_SaaS_UI_Motion", "04_Lower_Thirds_Va_Callouts"]},
    "endcard": {"vi": "End-card logo thương hiệu",
                "q": "logo outro brand close sting lockup wordmark",
                "boost": ["08_AfterEffects_SaaS_UI_Motion", "03_Typography_Chu_Va_Subtitles"]},
    "camera": {"vi": "Chuyển động máy quay (push-in, dolly, rack focus)",
               "q": "camera push-in dolly zoom rack focus drift pull-back",
               "boost": ["05_Camera_Light_Leaks_Overlays"]},
}
SCENE_ALIASES = {
    "mo-dau": "hook", "san-pham": "product", "loi-ich": "usp", "cong-dung": "usp",
    "thanh-phan": "ingredient", "chuyen-gia": "expert", "duoc-si": "expert", "the-ten": "expert",
    "phu-de": "subtitle", "so-lieu": "data", "danh-gia": "testimonial", "truoc-sau": "before-after",
    "chuyen-canh": "transition", "nen": "ambient", "kinh": "glass", "keu-goi": "cta",
    "ket": "endcard", "logo": "endcard", "may-quay": "camera",
}

# --------------------------------------------------------------------------------------
# Danh mục chuẩn nhúng sẵn (tầng 3): name|kind(b/c)|category-prefix|title|tags
# --------------------------------------------------------------------------------------
_EMBEDDED_RAW = """
cinematic-zoom|b|01|Cinematic Zoom|transition zoom cinematic blur
whip-pan|b|01|Whip Pan|transition whip pan motion-blur
whip-pan-cut|c|01|Whip Pan Cut|transition whip pan cut
light-leak|b|01|Light Leak|transition light leak warm film
organic-light-leak-overlay|b|01|Organic Light Leak Overlay|overlay light leak film warm
flash-through-white|b|01|Flash Through White|transition flash white impact
before-after-wipe|c|01|Before After Wipe|before after wipe comparison
iris-reveal|c|01|Iris Reveal|transition iris circle reveal
transitions-blur|b|01|Blur Transitions|transition blur dissolve
cross-warp-morph|b|01|Cross Warp Morph|transition shader morph warp
glitch|b|01|Glitch|transition glitch rgb digital
zoom-through-transition|c|01|Zoom Through|transition zoom push
glass-hero|b|02|Glass Hero|liquid glass hero apple premium
ios26-liquid-glass|b|02|iOS 26 Liquid Glass|liquid glass ios apple ui
liquid-glass-notification|b|02|Liquid Glass Notification|liquid glass notification apple
liquid-glass-widgets|b|02|Liquid Glass Widgets|liquid glass widget card apple
macos-tahoe-liquid-glass|b|02|macOS Tahoe Liquid Glass|liquid glass macos apple
vfx-liquid-glass|b|02|VFX Liquid Glass|liquid glass vfx refraction
glass-shard-title|b|02|Glass Shard Title|glass title shard premium
obsidian|b|02|Obsidian|glass obsidian dark premium
focus-blur-resolve|c|03|Focus Blur Resolve|text blur focus resolve title elegant
soft-blur-in|c|03|Soft Blur In|text blur soft fade elegant
blur-in|c|03|Blur In|text blur fade
bottom-up-letters|c|03|Bottom Up Letters|text letters rise stagger
headline-slam|c|03|Headline Slam|text headline slam impact hook
kinetic-center-build|c|03|Kinetic Center Build|text kinetic hook title
shimmer-sweep|c|03|Shimmer Sweep|text shimmer sweep gold sheen
caption-pill-karaoke|c|03|Caption Pill Karaoke|caption karaoke pill subtitle word
caption-highlight|c|03|Caption Highlight|caption highlight subtitle word
caption-gradient-fill|c|03|Caption Gradient Fill|caption gradient subtitle
typewriter|c|03|Typewriter|text typewriter typing
titlecard-calm|c|03|Titlecard Calm|title calm elegant card
logo-brand-close|c|03|Logo Brand Close|logo brand close outro
lt-clean-bar|b|04|Clean Bar Lower Third|lower-third name clean bar
lt-soft-pill|b|04|Soft Pill Lower Third|lower-third name pill soft
lt-kicker-name|b|04|Kicker Name Lower Third|lower-third name kicker expert
lt-dark-card|b|04|Dark Card Lower Third|lower-third name card dark
mk-specs-list|b|04|Specs List|specs list checklist callout
marker-checklist-card|c|04|Marker Checklist Card|checklist marker card list check
mk-callout-highlight|b|04|Callout Highlight|callout highlight emphasis
hw-callout-circle|c|04|Handwritten Callout Circle|callout circle handwritten pointer
hw-arrow|c|04|Handwritten Arrow|arrow handwritten pointer callout
mk-progress-stat|b|04|Progress Stat|progress stat percent data
push-in|c|05|Push In|camera push-in zoom
camera-dolly-zoom|b|05|Camera Dolly Zoom|camera dolly zoom vertigo
rack-focus|b|05|Rack Focus|camera focus rack blur
focus-rack|c|05|Focus Rack|camera focus rack
drift-hold|c|05|Drift Hold|camera drift micro-zoom ken-burns
godrays|b|05|God Rays|light godrays sun rays
lens-flare|b|05|Lens Flare|light lens flare
vfx-anamorphic-flare|b|05|Anamorphic Flare|light flare anamorphic cinematic
grain-overlay|c|05|Grain Overlay|grain film texture overlay
vignette|c|05|Vignette|vignette overlay cinematic
light-sweep-pass|c|05|Light Sweep Pass|light sweep gloss
product-turntable|b|06|Product Turntable|product turntable 3d rotate showcase
app-showcase|b|06|App Showcase|3d device showcase app
exploded-stack|b|06|Exploded Stack|3d exploded stack isometric ingredient
carousel-vision-1|b|06|Vision Carousel|3d carousel vision orbit
carousel-orbit-1|b|06|Orbit Carousel|3d carousel orbit cards
three-orbiting-cards|c|06|Three Orbiting Cards|3d orbit cards
vfx-iphone-device|b|06|iPhone Device|3d iphone device phone mock-ui
cosmic-orb|b|06|Cosmic Orb|3d orb cosmic glow
chrome-orb|b|07|Chrome Orb|orb chrome metal shader
liquid-metal|b|07|Liquid Metal|shader liquid metal chrome
mesh-gradient|b|07|Mesh Gradient|background gradient mesh shader
flowing-gradient|b|07|Flowing Gradient|background gradient flow
particle-image-reveal|c|07|Particle Image Reveal|particle reveal image ingredient
vfx-liquid-background|b|07|Liquid Background|background liquid shader
water|b|07|Water|water ripple shader liquid
aurora|b|07|Aurora|background light aurora shader
count-up|c|09|Count Up|count counter number stat
apple-money-count|b|09|Apple Money Count|money count number price
conic-progress-ring|c|09|Conic Progress Ring|progress ring percent data
animated-bar-chart|c|09|Animated Bar Chart|chart bar data
star-rating-fill|c|09|Star Rating Fill|star rating review
world-map|b|09|World Map|map world
testimonial-card|c|08|Testimonial Card|testimonial review card social-proof
social-proof-card|c|08|Social Proof Card|social-proof review card
cta-lockup|c|08|CTA Lockup|cta lockup close button
cta-close|c|08|CTA Close|cta close outro
logo-outro|b|08|Logo Outro|logo outro brand end
logo-sting|c|08|Logo Sting|logo sting brand
text-shimmer|c|08|Text Shimmer|text shimmer gloss
gloss-sweep|c|08|Gloss Sweep|gloss sweep shine
comparison-split|c|08|Comparison Split|comparison split before after
spring-pop|c|08|Spring Pop|pop spring badge
notification-stack|c|08|Notification Stack|notification stack card
"""


def _embedded_catalog() -> list[dict]:
    prefix_map = {k[:2]: k for k in CATEGORIES}
    items = []
    for line in _EMBEDDED_RAW.strip().splitlines():
        name, kind, cat, title, tags = line.split("|")
        kind_full = "block" if kind == "b" else "component"
        items.append({
            "name": name, "kind": kind_full, "category": prefix_map[cat], "title": title,
            "description": title, "tags": tags.split(), "duration": None, "dimensions": None,
            "files": [f"compositions/{name}.html" if kind_full == "block"
                      else f"compositions/components/{name}.html"],
        })
    return items


# --------------------------------------------------------------------------------------
# Chuẩn hoá & tách từ
# --------------------------------------------------------------------------------------
def strip_accents(text: str) -> str:
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def tokenize(text: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", strip_accents(text)) if t]


def expand_query(query: str) -> tuple[list[tuple[str, list[str]]], list[str]]:
    """Trả về (danh sách nhóm khái niệm (nhãn, [synonyms]), danh sách cụm VI đã khớp)."""
    norm = " " + " ".join(tokenize(query)) + " "
    matched_vi: list[str] = []
    groups: list[tuple[str, list[str]]] = []
    for key in sorted(VI_EN, key=len, reverse=True):
        pat = f" {key} "
        if pat in norm:
            matched_vi.append(key)
            syns: list[str] = []
            for t in VI_EN[key]:
                for sub in tokenize(t) + ([strip_accents(t)] if "-" in t else []):
                    if sub not in syns:
                        syns.append(sub)
            groups.append((key, syns))
            norm = norm.replace(pat, " ")
    for tok in norm.split():
        if tok not in STOPWORDS and len(tok) > 1:
            groups.append((tok, [tok]))
    return groups, matched_vi


# --------------------------------------------------------------------------------------
# Nạp catalog
# --------------------------------------------------------------------------------------
@dataclass
class Catalog:
    items: list[dict]
    source: str
    pack_dir: Path | None = None
    notes: list[str] = field(default_factory=list)


def find_pack_dir(explicit: str | None = None) -> Path | None:
    cands: list[Path] = []
    if explicit:
        cands.append(Path(explicit))
    env = os.environ.get("FCP_HYPERFRAMES_PACK")
    if env:
        cands.append(Path(env))
    cands.extend(PACK_CANDIDATES)
    for c in cands:
        try:
            if c.is_dir() and ((c / "fcp_pack_manifest.json").is_file() or (c / "registry_metadata").is_dir()):
                return c
        except OSError:
            continue
    return None


def _scan_registry_metadata(pack: Path) -> list[dict]:
    manifest_cat: dict[str, str] = {}
    items = []
    for f in sorted((pack / "registry_metadata").glob("*.json")):
        try:
            meta = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        kind = "component" if "component" in str(meta.get("type", "")) else "block"
        items.append({
            "name": meta.get("name", f.stem), "kind": kind,
            "category": manifest_cat.get(meta.get("name", ""), guess_category(meta)),
            "title": meta.get("title", f.stem), "description": meta.get("description", ""),
            "tags": meta.get("tags") or [], "duration": meta.get("duration"),
            "dimensions": meta.get("dimensions"),
            "files": [x.get("target") or x.get("path") for x in meta.get("files") or []],
        })
    return items


def guess_category(meta: dict) -> str:
    blob = " ".join([meta.get("name", ""), meta.get("title", ""), " ".join(meta.get("tags") or [])]).lower()
    rules = [
        ("02_Liquid_Glass_Apple", ["glass", "obsidian"]),
        ("04_Lower_Thirds_Va_Callouts", ["lower-third", "lt-", "callout", "hw-", "mk-"]),
        ("09_Charts_Counters_Maps_Data", ["chart", "map", "count", "code", "data"]),
        ("06_3D_ThreeJS_Spatial_Orbits", ["3d", "three", "orbit", "carousel-circle", "vision"]),
        ("03_Typography_Chu_Va_Subtitles", ["caption", "text", "type", "title", "letters"]),
        ("01_Transitions_Chuyen_Canh", ["transition", "wipe", "dissolve", "cut"]),
        ("05_Camera_Light_Leaks_Overlays", ["camera", "flare", "grain", "overlay", "light"]),
        ("07_Shaders_Orbs_Particles_VFX", ["shader", "webgpu", "webgl", "particle", "orb", "vfx"]),
    ]
    for cat, keys in rules:
        if any(k in blob for k in keys):
            return cat
    return "08_AfterEffects_SaaS_UI_Motion"


def load_catalog(pack_dir: str | None = None, force: str | None = None) -> Catalog:
    """force: None | 'pack' | 'snapshot' | 'embedded' (dùng cho self-test)."""
    notes: list[str] = []
    if force in (None, "pack"):
        pack = find_pack_dir(pack_dir)
        if pack:
            mf = pack / "fcp_pack_manifest.json"
            if mf.is_file():
                try:
                    items = json.loads(mf.read_text(encoding="utf-8"))
                    if isinstance(items, list) and items:
                        return Catalog(items, f"pack-manifest ({len(items)})", pack)
                except (OSError, json.JSONDecodeError) as e:
                    notes.append(f"manifest lỗi: {e}")
            items = _scan_registry_metadata(pack)
            if items:
                return Catalog(items, f"pack-registry_metadata ({len(items)})", pack, notes)
        elif force == "pack":
            return Catalog([], "pack-missing", None, ["không tìm thấy kho pack"])
        notes.append("không tìm thấy kho fcp_hyperframes_pack trên máy -> dùng danh mục dự phòng")
    if force in (None, "snapshot") and SNAPSHOT_FILE.is_file():
        try:
            data = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
            items = data.get("items", data) if isinstance(data, dict) else data
            if items:
                return Catalog(items, f"snapshot ({len(items)})", None, notes)
        except (OSError, json.JSONDecodeError) as e:
            notes.append(f"snapshot lỗi: {e}")
    items = _embedded_catalog()
    return Catalog(items, f"embedded ({len(items)})", None, notes)


# --------------------------------------------------------------------------------------
# Lọc nhóm & chấm điểm
# --------------------------------------------------------------------------------------
def resolve_category(value: str | None) -> str | None:
    if not value:
        return None
    v = strip_accents(value).strip().replace("_", " ")
    for key, info in CATEGORIES.items():
        if strip_accents(key).replace("_", " ") == v or key.lower().startswith(v.replace(" ", "_")):
            return key
    for key, info in CATEGORIES.items():
        if v in [strip_accents(a) for a in info["alias"]]:
            return key
    for key in CATEGORIES:
        if v and v in strip_accents(key).replace("_", " "):
            return key
    raise SystemExit(f"[!] Không nhận diện được nhóm '{value}'. Dùng --list-categories để xem 9 nhóm.")


def _orientation_of(item: dict) -> str | None:
    d = item.get("dimensions") or {}
    w, h = d.get("width"), d.get("height")
    if not w or not h:
        return None
    if h > w:
        return "vertical"
    if w > h:
        return "horizontal"
    return "square"


def _score_token(tok: str, name_toks: set[str], title_toks: set[str],
                 tag_toks: set[str], desc_toks: set[str], vocab: set[str]) -> float:
    s = 0.0
    if tok in name_toks:
        s = max(s, 4.0)
    if tok in title_toks:
        s = max(s, 3.0)
    if tok in tag_toks:
        s = max(s, 2.6)
    if tok in desc_toks:
        s = max(s, 1.0)
    if s == 0.0 and len(tok) >= 4:
        close = difflib.get_close_matches(tok, list(vocab), n=1, cutoff=0.84)
        if close:
            s = 1.4
        elif any(v.startswith(tok) or tok.startswith(v) for v in vocab if len(v) >= 4):
            s = 1.2
    return s


def score_item(item: dict, groups: list[tuple[str, list[str]]], boosts: list[str],
               orientation: str | None) -> tuple[float, list[str]]:
    name_toks = set(tokenize(item.get("name", "")))
    title_toks = set(tokenize(item.get("title", "")))
    tag_toks = set()
    for t in item.get("tags") or []:
        tag_toks.update(tokenize(t))
    desc_toks = set(tokenize(item.get("description", "")))
    vocab = name_toks | title_toks | tag_toks
    score, hits = 0.0, []
    for i, (_label, syns) in enumerate(groups):
        w = 1.0 if i < 12 else 0.65
        best_s, best_tok = 0.0, ""
        for j, tok in enumerate(syns):
            s = _score_token(tok, name_toks, title_toks, tag_toks, desc_toks, vocab)
            if s > 0:
                s *= 1.0 if j == 0 else max(0.85, 1.0 - 0.03 * j)
            if s > best_s:
                best_s, best_tok = s, tok
        if best_s > 0:
            hits.append(best_tok)
            score += best_s * w
    if groups and hits:
        score *= 1.0 + 0.4 * (len(hits) / len(groups))  # thưởng độ phủ khái niệm
    if score and item.get("category") in boosts:
        score += 2.5 if boosts and item.get("category") == boosts[0] else 1.5
    if score and orientation:
        o = _orientation_of(item)
        if o == orientation:
            score += 1.0
        elif o and o != orientation and orientation != "any":
            score -= 0.8
    return round(score, 3), hits


def _family_stem(name: str) -> str:
    return re.sub(r"-\d+$", "", name)


def search(catalog: Catalog, query: str = "", category: str | None = None, top: int = 5,
           scene: str | None = None, orientation: str | None = None, kind: str | None = None,
           dedupe_families: bool = True) -> list[dict]:
    boosts: list[str] = []
    q = query or ""
    if scene:
        key = SCENE_ALIASES.get(scene, scene)
        if key not in SCENE_PRESETS:
            raise SystemExit(f"[!] Cảnh '{scene}' chưa có preset. Dùng --list-scenes.")
        preset = SCENE_PRESETS[key]
        q = f"{q} {preset['q']}".strip()
        boosts = list(preset["boost"])
    cat_key = resolve_category(category)
    groups, _ = expand_query(q)
    results = []
    for it in catalog.items:
        if cat_key and it.get("category") != cat_key:
            continue
        if kind and it.get("kind") != kind:
            continue
        if groups:
            s, hits = score_item(it, groups, boosts, orientation)
            if s <= 0:
                continue
        else:
            s, hits = 0.0, []
        results.append({**it, "score": s, "hits": hits})
    results.sort(key=lambda r: (-r["score"], r.get("name", "")))
    if dedupe_families and top <= 12:
        picked, seen_fam = [], set()
        for r in results:
            fam = _family_stem(r.get("name", ""))
            if fam in seen_fam:
                continue
            seen_fam.add(fam)
            picked.append(r)
            if len(picked) >= max(1, top):
                break
        return picked
    return results[: max(1, top)]


def install_command(names: list[str], pack: Path | None) -> str:
    copier = (pack / "copy_fcp_effect.py") if pack else Path("<fcp_hyperframes_pack>/copy_fcp_effect.py")
    return f'python -X utf8 "{copier.as_posix()}" "<project_dir>" ' + " ".join(names)


def print_results(results: list[dict], catalog: Catalog, header: str) -> None:
    print(f"🔎 {header}")
    print(f"   Nguồn danh mục: {catalog.source}" + (f" @ {catalog.pack_dir}" if catalog.pack_dir else ""))
    for n in catalog.notes:
        print(f"   ⚠ {n}")
    if not results:
        print("   (không có kết quả — thử từ khóa tiếng Anh hoặc bỏ --category)")
        return
    for i, r in enumerate(results, 1):
        cat = r.get("category", "?")
        o = _orientation_of(r) or "-"
        dur = r.get("duration")
        f0 = (r.get("files") or ["?"])[0]
        exists = ""
        if catalog.pack_dir:
            exists = " ✅" if (catalog.pack_dir / f0).exists() else " ❌thiếu-file"
        print(f"{i:>2}. {r['name']}  [{r.get('kind')}] · {cat} · score={r['score']} · {o}"
              + (f" · {dur}s" if dur else ""))
        print(f"    {r.get('title','')}: {str(r.get('description',''))[:150]}")
        print(f"    file: {f0}{exists}" + (f" · khớp: {', '.join(r['hits'][:6])}" if r.get("hits") else ""))
    print("\n📦 Lệnh chép offline Top kết quả:")
    print("   " + install_command([r["name"] for r in results], catalog.pack_dir))


# --------------------------------------------------------------------------------------
# Snapshot
# --------------------------------------------------------------------------------------
def write_snapshot(catalog: Catalog, out: Path) -> int:
    keep = ("name", "kind", "category", "title", "description", "tags", "duration", "dimensions", "files")
    items = [{k: it.get(k) for k in keep} for it in catalog.items]
    for it in items:
        if it.get("description"):
            it["description"] = str(it["description"])[:220]
    out.write_text(json.dumps({"source": catalog.source, "count": len(items), "items": items},
                              ensure_ascii=False, indent=0), encoding="utf-8")
    return len(items)


# --------------------------------------------------------------------------------------
# Self-test
# --------------------------------------------------------------------------------------
def self_test() -> int:
    errors: list[str] = []

    def check(cond: bool, msg: str) -> None:
        print(("  ✔ " if cond else "  ✘ ") + msg)
        if not cond:
            errors.append(msg)

    print("[self-test] offline_pack_finder.py")
    check(strip_accents("Chuyển cảnh Đẹp") == "chuyen canh dep", "bỏ dấu tiếng Việt (đ->d)")
    groups, vi = expand_query("chữ vàng ánh kim quét sáng sang trọng")
    flat_toks = {t for _, syns in groups for t in syns}
    check("shimmer" in flat_toks and "gold" in flat_toks, "dịch cụm VI -> EN (chữ vàng/ánh kim)")
    check(resolve_category("02") == "02_Liquid_Glass_Apple", "resolve nhóm theo mã 02")
    check(resolve_category("kính lỏng") == "02_Liquid_Glass_Apple", "resolve nhóm theo alias VI")
    check(resolve_category("Transitions") == "01_Transitions_Chuyen_Canh", "resolve nhóm theo tên EN")

    emb = load_catalog(force="embedded")
    check(len(emb.items) >= 60, f"danh mục nhúng sẵn đủ lớn ({len(emb.items)} mục)")
    check({it["category"] for it in emb.items} == set(CATEGORIES), "danh mục nhúng phủ đủ 9 nhóm")
    r = search(emb, "kính lỏng apple", top=5)
    check(bool(r) and all(x["category"] == "02_Liquid_Glass_Apple" for x in r[:3]),
          "query 'kính lỏng apple' -> Top3 thuộc nhóm 02")
    r = search(emb, "thẻ tên dược sĩ", top=5)
    check(bool(r) and r[0]["name"].startswith("lt-"), "query 'thẻ tên dược sĩ' -> Top1 là lower-third lt-*")
    r = search(emb, "", category="09", top=50)
    check(bool(r) and all(x["category"].startswith("09") for x in r), "lọc --category 09 không lẫn nhóm khác")
    for sc in SCENE_PRESETS:
        rs = search(emb, "", scene=sc, top=5)
        if len(rs) < 3:
            errors.append(f"preset {sc} trả < 3 kết quả")
    check(not any(e.startswith("preset") for e in errors), f"đủ {len(SCENE_PRESETS)} preset cảnh đều trả >= 3 gợi ý")
    r = search(emb, "", scene="product", top=5)
    check(r[0]["category"] in ("06_3D_ThreeJS_Spatial_Orbits", "02_Liquid_Glass_Apple"),
          "preset product -> ưu tiên 3D/Glass")

    snap = load_catalog(force="snapshot")
    if snap.source.startswith("snapshot"):
        check(len(snap.items) >= 400, f"snapshot sidecar đầy đủ ({len(snap.items)} mục)")
    else:
        print("  • snapshot sidecar chưa có (bỏ qua)")

    pack = load_catalog(force="pack")
    if pack.pack_dir:
        check(len(pack.items) == 448, f"kho thật có đúng 448 hiệu ứng ({len(pack.items)})")
        cats = {it.get("category") for it in pack.items}
        check(cats == set(CATEGORIES), "kho thật đủ 9 nhóm chuẩn")
        r = search(pack, "liquid glass", top=5)
        check(bool(r) and r[0]["category"] == "02_Liquid_Glass_Apple", "kho thật: 'liquid glass' -> nhóm 02")
        missing = [x["name"] for x in r if not (pack.pack_dir / (x.get("files") or [""])[0]).exists()]
        check(not missing, f"kho thật: file nguồn Top5 tồn tại {missing or ''}")
        r = search(pack, "", scene="hook", orientation="vertical", top=5)
        check(len(r) == 5, "kho thật: preset hook 9:16 trả đủ 5")
        check((pack.pack_dir / "copy_fcp_effect.py").is_file(), "kho thật: có copy_fcp_effect.py")
    else:
        print("  • máy chưa có kho fcp_hyperframes_pack — chỉ kiểm danh mục dự phòng")

    if errors:
        print(f"SELF_TEST_FAIL ({len(errors)} lỗi)")
        return 1
    print("SELF_TEST_OK")
    return 0


# --------------------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Gợi ý Top-N hiệu ứng HyperFrames Offline (448) cho từng cảnh TVC / Talking-Head.")
    ap.add_argument("--query", "-q", default="", help="Mô tả cảnh (Việt hoặc Anh), vd 'chữ vàng mở nét sang trọng'")
    ap.add_argument("--category", "-c", help="Lọc nhóm: mã 01..09, tên nhóm hoặc alias (glass, 3d, lower-third...)")
    ap.add_argument("--top", "-n", type=int, default=5, help="Số kết quả (mặc định 5)")
    ap.add_argument("--scene", "-s", help="Preset cảnh TVC/Talking-Head (xem --list-scenes)")
    ap.add_argument("--orientation", choices=["vertical", "horizontal", "square", "any"],
                    help="Ưu tiên khung 9:16 / 16:9 / 1:1")
    ap.add_argument("--kind", choices=["block", "component"], help="Chỉ lấy block hoặc component")
    ap.add_argument("--all-variants", action="store_true", help="Giữ cả các biến thể đánh số (-1..-5)")
    ap.add_argument("--pack-dir", help="Đường dẫn kho fcp_hyperframes_pack (mặc định tự dò)")
    ap.add_argument("--json", action="store_true", help="In kết quả JSON")
    ap.add_argument("--list-categories", action="store_true", help="Liệt kê 9 nhóm + số lượng")
    ap.add_argument("--list-scenes", action="store_true", help="Liệt kê preset cảnh")
    ap.add_argument("--write-snapshot", action="store_true",
                    help="Ghi offline_pack_catalog_snapshot.json cạnh script từ kho thật (để mang sang máy khác)")
    ap.add_argument("--self-test", action="store_true", help="Chạy kiểm thử nội bộ, in SELF_TEST_OK")
    a = ap.parse_args(argv)

    if a.self_test:
        return self_test()

    if a.list_scenes:
        for k, v in SCENE_PRESETS.items():
            al = [x for x, y in SCENE_ALIASES.items() if y == k]
            print(f"  {k:<13} {v['vi']}" + (f"  (alias: {', '.join(al)})" if al else ""))
        return 0

    cat = load_catalog(a.pack_dir)

    if a.write_snapshot:
        if not cat.pack_dir:
            print("[!] Không có kho thật để chụp snapshot.")
            return 2
        n = write_snapshot(cat, SNAPSHOT_FILE)
        print(f"[OK] Đã ghi {n} mục -> {SNAPSHOT_FILE}")
        return 0

    if a.list_categories:
        counts: dict[str, int] = {}
        for it in cat.items:
            counts[it.get("category", "?")] = counts.get(it.get("category", "?"), 0) + 1
        print(f"Nguồn: {cat.source}")
        for k, v in CATEGORIES.items():
            print(f"  {k:<34} {counts.get(k, 0):>4}  {v['vi']}")
        print(f"  {'TỔNG':<34} {sum(counts.values()):>4}")
        return 0

    if not a.query and not a.scene and not a.category:
        ap.print_help()
        return 1

    res = search(cat, a.query, a.category, a.top, a.scene, a.orientation, a.kind,
                 dedupe_families=not a.all_variants)
    if a.json:
        print(json.dumps({
            "source": cat.source, "pack_dir": str(cat.pack_dir) if cat.pack_dir else None,
            "query": a.query, "scene": a.scene, "category": resolve_category(a.category),
            "results": [{k: r.get(k) for k in ("name", "kind", "category", "title", "score", "hits",
                                                "duration", "dimensions", "files", "description")}
                        for r in res],
            "install": install_command([r["name"] for r in res], cat.pack_dir),
        }, ensure_ascii=False, indent=2))
    else:
        hdr = f"Top {a.top}" + (f" · cảnh '{a.scene}'" if a.scene else "") + (f" · '{a.query}'" if a.query else "")
        print_results(res, cat, hdr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
