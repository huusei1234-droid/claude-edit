#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Nhân bản DNA nhịp cắt, chuyển động camera, bảng 5 màu HEX và nhịp Micro-SFX từ reverse_blueprint.json thành dàn ý tập phim mới cho HyperFrames / CapCut / Full Studio V7."""

from __future__ import annotations

import argparse
from collections import Counter
import datetime
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
import unicodedata


for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors=_stream.errors)


BANNED_SFX_FILE = "Whoosh - Lướt chuyển cảnh cơ bản.mp3"
VALID_CAMERA_MOTIONS = (
    "STATIC",
    "PUSH_IN",
    "PULL_OUT",
    "PAN_LEFT",
    "PAN_RIGHT",
    "TILT_UP",
    "TILT_DOWN",
)

SAFE_ZONE_9X16 = {
    "canvas": "1080x1920",
    "forbidden_bands": {
        "top_y": [0, 248],
        "bottom_y": [1548, 1920],
        "left_x": [0, 52],
        "right_upper_x_below_860": [1026, 1080],
        "right_lower_interaction_x_860_to_1548": [886, 1080],
    },
    "safe_upper_box": {"x": [54, 1024], "y": [250, 860]},
    "safe_lower_box": {"x": [54, 884], "y": [860, 1545]},
    "caption_y_range_px": [1360, 1525],
    "caption_capcut_y_range": [-0.58, -0.45],
}

CAMERA_EXECUTION_MAP: dict[str, dict[str, str]] = {
    "STATIC": {
        "hyperframes": "transform: scale(1.0) (giữ tĩnh hoặc micro-breathing <= 1.02 nếu shot > 2.2s)",
        "capcut_vf": "Khóa tĩnh 0px shift (nếu tĩnh > 2.2s dùng Micro-Zoom nhẹ 1.00 -> 1.03)",
        "ai_prompt": "locked tripod static camera, steady framing, subtle natural ambient motion only",
    },
    "PUSH_IN": {
        "hyperframes": "gsap.fromTo(el, {scale: 1.0}, {scale: 1.07, ease: 'power1.inOut'})",
        "capcut_vf": "Keyframe Scale 1.00 -> 1.06 (Ken Burns tiến vào điểm nhấn mắt/sản phẩm)",
        "ai_prompt": "smooth slow cinematic dolly push-in toward subject, stable horizon",
    },
    "PULL_OUT": {
        "hyperframes": "gsap.fromTo(el, {scale: 1.07}, {scale: 1.0, ease: 'power1.out'})",
        "capcut_vf": "Keyframe Scale 1.07 -> 1.00 (mở rộng không gian bối cảnh)",
        "ai_prompt": "smooth slow dolly pull-out revealing full environment and context",
    },
    "PAN_LEFT": {
        "hyperframes": "gsap.fromTo(el, {xPercent: 3, scale: 1.06}, {xPercent: -3, ease: 'none'})",
        "capcut_vf": "Keyframe Pos X dịch mượt phải sang trái (+40px -> -40px, scale 1.06)",
        "ai_prompt": "smooth horizontal gimbal pan left across scene, steady motion",
    },
    "PAN_RIGHT": {
        "hyperframes": "gsap.fromTo(el, {xPercent: -3, scale: 1.06}, {xPercent: 3, ease: 'none'})",
        "capcut_vf": "Keyframe Pos X dịch mượt trái sang phải (-40px -> +40px, scale 1.06)",
        "ai_prompt": "smooth horizontal gimbal pan right across scene, steady motion",
    },
    "TILT_UP": {
        "hyperframes": "gsap.fromTo(el, {yPercent: 3, scale: 1.06}, {yPercent: -3, ease: 'power1.out'})",
        "capcut_vf": "Keyframe Pos Y đẩy từ dưới lên trên (+45px -> -45px, scale 1.06)",
        "ai_prompt": "smooth upward vertical camera tilt revealing vertical detail",
    },
    "TILT_DOWN": {
        "hyperframes": "gsap.fromTo(el, {yPercent: -3, scale: 1.06}, {yPercent: 3, ease: 'power1.out'})",
        "capcut_vf": "Keyframe Pos Y hạ từ trên xuống dưới (-45px -> +45px, scale 1.06)",
        "ai_prompt": "smooth downward vertical camera tilt landing on hero detail",
    },
}


# 5 Thương hiệu / Hệ sinh thái chủ lực Full Studio V7
BRAND_PRESETS: dict[str, dict] = {
    "htpm": {
        "brand_key": "htpm",
        "filename_prefix": "HTPM",
        "display_name": "Hằng Thu Pharma (HTPM)",
        "industry": "Dược mỹ phẩm & Thực phẩm bảo vệ sức khỏe phụ nữ",
        "palette_5hex": ["#2A0817", "#C91860", "#0B7A53", "#F6CF65", "#FFD6E5"],
        "color_roles": {
            "dark_anchor": "#2A0817",
            "primary_brand": "#C91860",
            "support_trust": "#0B7A53",
            "accent_highlight": "#F6CF65",
            "light_surface": "#FFD6E5",
        },
        "gradient_preset": "rose_silk",
        "text_gradient_5stop": "linear-gradient(90deg, #C91860 0%, #FF6B9E 28%, #FFF0F5 50%, #F6CF65 76%, #C91860 100%)",
        "fonts": {
            "headline": "Fraunces-Black",
            "subhead": "BeVietnamPro-SemiBold",
            "script": "DancingScript-Bold",
        },
        "lut": "01_HTPM_Beauty_Rosy_Skin.cube",
        "voice_profile": "THANH THANH TVC (78ef243f)",
        "target_lufs": -14.0,
        "true_peak_max_dbtp": -1.0,
        "recommended_asl_range_s": [1.2, 2.5],
        "sfx_palette": {
            "transition": "Whoosh - Gió lướt chữ nhẹ (Swoosh 02).mp3",
            "emphasis": "sfx_pop_clean.mp3",
            "detail": "sfx_click_soft.mp3",
            "climax": "sfx_ping_glass.mp3",
            "gain_offset_db": -11.0,
            "rule": "Tránh tiếng nổ Boom to; dùng Tactile Micro-SFX -9 đến -14 dB dưới Voice. Nếu là Chị Hằng ngồi bàn tư vấn thì tắt 0% BGM.",
        },
        "overlay_physics": {
            "text_entry": "Bidirectional Blur-Focus (blur 18px->0px, scale 0.92->1.00 trong 0.26s)",
            "text_exit": "Blur-Focus Out (blur 0->14px, opacity 1->0 trong 0.20s)",
            "card_entry": "Drop-Bounce (overshoot ~6%) + Landing Ripple Ring + khóa ảnh thật SP_*_CUTOUT.png (0% hộp trắng giả)",
            "bling_allowed": True,
        },
        "mandatory_rules": [
            "Khóa 100% ảnh sản phẩm thật SP_*_CUTOUT.png trong refs và packshot (0% hộp trắng giả).",
            "0px kéo khung hình mẫu ngồi bàn; đặt B-roll/icon phía sau vai mẫu nếu tách RVM.",
            "Lưu phẳng theo ngày `<YYMMDD> HTPM <tên tiếng Việt có dấu> final.mp4` (16:9 vào Ngang\\).",
            "Chèn miễn trừ TPBVSK khi nêu công dụng: 'Thực phẩm này không phải là thuốc và không có tác dụng thay thế thuốc chữa bệnh.'",
        ],
    },
    "avpm": {
        "brand_key": "avpm",
        "filename_prefix": "AVPM",
        "display_name": "An Vượng Pharma (AVPM)",
        "industry": "Thực phẩm dinh dưỡng & Chăm sóc sức khỏe chủ động",
        "palette_5hex": ["#132A23", "#0D7C5F", "#47A88C", "#F4B400", "#F3FAF7"],
        "color_roles": {
            "dark_anchor": "#132A23",
            "primary_brand": "#0D7C5F",
            "support_trust": "#47A88C",
            "accent_highlight": "#F4B400",
            "light_surface": "#F3FAF7",
        },
        "gradient_preset": "emerald_clean_matte",
        "text_gradient_5stop": "linear-gradient(90deg, #0D7C5F 0%, #24A17E 30%, #FFFFFF 52%, #F4B400 78%, #0D7C5F 100%)",
        "fonts": {
            "headline": "BeVietnamPro-ExtraBold",
            "subhead": "Montserrat-SemiBold",
            "script": "BeVietnamPro-Medium",
        },
        "lut": "02_HTPM_Clean_Medical_Clinical.cube",
        "voice_profile": "Giọng Chị Hậu / Chuyên gia AVPM",
        "target_lufs": -14.0,
        "true_peak_max_dbtp": -1.0,
        "recommended_asl_range_s": [1.8, 2.7],
        "sfx_palette": {
            "transition": "Whoosh - Gió lướt chữ nhẹ (Swoosh 02).mp3",
            "emphasis": "sfx_pop_clean.mp3",
            "detail": "sfx_click_soft.mp3",
            "climax": "sfx_ping_glass.mp3",
            "gain_offset_db": -12.0,
            "rule": "Giữ âm thanh đời thường tự nhiên (ASMR rót nước, khuấy ly); 0% hiệu ứng lấp lánh/kim tuyến hay SFX hoạt hình quá đà.",
        },
        "overlay_physics": {
            "text_entry": "Bidirectional Blur-Focus sạch (blur 16px->0px, không kim tuyến)",
            "text_exit": "Blur-Focus Out (0.20s)",
            "card_entry": "Clean Slide/Drop-Bounce nhẹ, 0% Bling-Bling và 0% hạt lấp lánh",
            "bling_allowed": False,
        },
        "mandatory_rules": [
            "Luật thép An Vượng: 0% Bling-Bling và 0% kim tuyến trong prompt, đồ họa, chữ và chuyển cảnh.",
            "Nhịp cắt nhanh chuẩn 1.8s–2.7s/shot, hành động sinh hoạt đời thường khớp lời thoại.",
            "Sản phẩm pha gói (AV Protein, Bojomi, Curcumilk, Collamela) bắt buộc đủ 4 bước: mở gói -> đổ bột -> thêm nước -> khuấy đều.",
            "Khóa ảnh mốc AV_MODEL_FACE_ANCHOR + AV_MODEL_BODY_ANCHOR + SKU_REF; cấm từ 'chữa khỏi dứt điểm', 'thuốc đặc trị'.",
        ],
    },
    "viethan": {
        "brand_key": "viethan",
        "filename_prefix": "Việt Hàn",
        "display_name": "Phòng khám Đa khoa Quốc tế Việt Hàn & Thiện Trang",
        "industry": "Y tế - Phòng khám Đa khoa Quốc tế & Quảng cáo chuyển đổi",
        "palette_5hex": ["#0A3820", "#0D9346", "#1D4ED8", "#F7C313", "#FFFFFF"],
        "color_roles": {
            "dark_anchor": "#0A3820",
            "primary_brand": "#0D9346",
            "support_trust": "#1D4ED8",
            "accent_highlight": "#F7C313",
            "light_surface": "#FFFFFF",
        },
        "gradient_preset": "grad-emerald",
        "text_gradient_5stop": "linear-gradient(90deg, #0D9346 0%, #22C55E 28%, #FFFFFF 52%, #F7C313 78%, #0A6C34 100%)",
        "fonts": {
            "headline": "Montserrat-Bold",
            "subhead": "BeVietnamPro-SemiBold",
            "impact": "Oswald-Bold",
        },
        "lut": "02_HTPM_Clean_Medical_Clinical.cube",
        "voice_profile": "Giọng Chuyên Khoa Rõ Nét & Thuyết Phục",
        "target_lufs": -11.0,
        "true_peak_max_dbtp": -0.8,
        "recommended_asl_range_s": [1.0, 2.2],
        "sfx_palette": {
            "transition": "Whoosh - Gió lướt chữ nhẹ (Swoosh 02).mp3",
            "emphasis": "Pop - Hiện chữ nảy nhẹ gọn 02.mp3",
            "detail": "sfx_click_soft.mp3",
            "climax": "sfx_ping_glass.mp3",
            "gain_offset_db": -10.5,
            "rule": "Khi bật chuỗi 5–6 ô Bento B-roll chuyên khoa, nâng cao độ +1 semitone cho mỗi ô liên tiếp rồi chốt Ping.",
        },
        "overlay_physics": {
            "text_entry": "Bidirectional Blur-Focus + Viền trắng dày chữ 2 màu Xanh–Đỏ nổi bật",
            "text_exit": "Blur-Focus Out (0.20s)",
            "card_entry": "Bento 5–6 ô bo góc bật lần lượt theo thoại kèm Drop-Bounce + Landing Ripple Ring",
            "bling_allowed": False,
        },
        "mandatory_rules": [
            "Áp khung viền thương hiệu cố định xuyên suốt và End-card mặt tiền 36 Phan Chu Trinh / 85 Nguyễn Trãi, Hotline 0779 36 36 79.",
            "2 mẫu Hook 3s chuẩn: Câu hỏi nỗi đau bệnh thầm lặng hoặc Tung gói ưu đãi neo giá 3 tầng.",
            "Âm lượng quảng cáo Reels Ads chuẩn -11.0 LUFS (True Peak <= -0.8 dBTP); bản Recap 16:9 chuẩn -14.0 LUFS.",
        ],
    },
    "salon": {
        "brand_key": "salon",
        "filename_prefix": "Salon",
        "display_name": "Salon Tóc & Spa Không Gian Dịch Vụ Cao Cấp",
        "industry": "Salon Tóc, Spa dưỡng sinh & Không gian dịch vụ sang trọng",
        "palette_5hex": ["#121216", "#2A1F18", "#B6892B", "#F7E29C", "#FAF6EE"],
        "color_roles": {
            "dark_anchor": "#121216",
            "primary_brand": "#2A1F18",
            "support_trust": "#B6892B",
            "accent_highlight": "#F7E29C",
            "light_surface": "#FAF6EE",
        },
        "gradient_preset": "gold_champagne",
        "text_gradient_5stop": "linear-gradient(90deg, #9B6E1C 0%, #D4AF37 26%, #FFF8D6 50%, #F7E29C 74%, #A87922 100%)",
        "fonts": {
            "headline": "PlayfairDisplay-ExtraBold",
            "subhead": "BeVietnamPro-Bold",
            "script": "GreatVibes-Regular",
        },
        "lut": "03_MS_NoiThat_Luxury_Walnut_Gold.cube",
        "voice_profile": "Giọng Sang Trọng Ấm Áp / Review KOL",
        "target_lufs": -14.0,
        "true_peak_max_dbtp": -1.0,
        "recommended_asl_range_s": [1.4, 2.8],
        "sfx_palette": {
            "transition": "Whoosh - Gió lướt chữ nhẹ (Swoosh 02).mp3",
            "emphasis": "Swish / Deep woosh (xoay vòng 23 màu âm sang trọng)",
            "detail": "ASMR kéo cắt / nước gội / hơi nước spa",
            "climax": "sfx_ping_glass.mp3",
            "gain_offset_db": -12.0,
            "rule": "TUYỆT ĐỐI loại bỏ tiếng Pop hoạt hình rẻ tiền; chỉ xoay vòng Whoosh / Deep Woosh / Swish và ASMR dịch vụ thật.",
        },
        "overlay_physics": {
            "text_entry": "Bảng tiêu đề trượt ngược Đen–Vàng kiểu Final Cut Pro + Bidirectional Blur-Focus",
            "text_exit": "Trượt thu vào mặt nạ + Blur Out (0.20s)",
            "card_entry": "Slide đa khung hình 9:16 + 16:9 trên nền tối đặc 100% (0% lộ khung cắt biên)",
            "bling_allowed": True,
        },
        "mandatory_rules": [
            "Khử 100% frame đen/nháy trắng tại biên chuyển cảnh; giữ nền slide đặc 100% không làm mờ lộ Track 0.",
            "Dùng Slow-motion mượt 0.7x–0.8x cho cảnh thao tác làm tóc/gội dưỡng sinh và không gian VIP.",
            "Nếu chiếu màn hình TV 16:9: phụ đề IN HOA >= 43px; nếu Reels 9:16: khóa cứng 5 Vùng Đen Cấm.",
        ],
    },
    "bds": {
        "brand_key": "bds",
        "filename_prefix": "BĐS",
        "display_name": "Podcast Doanh Nhân & Bất Động Sản Cao Cấp",
        "industry": "Bất động sản hạng sang, Tài chính & Podcast Doanh nhân",
        "palette_5hex": ["#141820", "#1F42A6", "#24B2E0", "#84FFF6", "#D99B38"],
        "color_roles": {
            "dark_anchor": "#141820",
            "primary_brand": "#1F42A6",
            "support_trust": "#24B2E0",
            "accent_highlight": "#84FFF6",
            "light_surface": "#D99B38",
        },
        "gradient_preset": "cyan_ice_and_gold_luxury",
        "text_gradient_5stop": "linear-gradient(90deg, #1F42A6 0%, #24B2E0 28%, #84FFF6 50%, #24B2E0 72%, #1F42A6 100%)",
        "fonts": {
            "headline": "Unbounded-Black",
            "subhead": "BarlowCondensed-ExtraBoldItalic",
            "script": "WindSong-Medium",
        },
        "lut": "03_MS_NoiThat_Luxury_Walnut_Gold.cube",
        "voice_profile": "Giọng Doanh Nhân Trầm Vững / Phỏng Vấn Thực Tế",
        "target_lufs": -14.0,
        "true_peak_max_dbtp": -1.5,
        "recommended_asl_range_s": [1.8, 3.8],
        "sfx_palette": {
            "transition": "Whoosh - Gió lướt chữ nhẹ (Swoosh 02).mp3",
            "emphasis": "sfx_click_soft.mp3",
            "detail": "Paper Turn / Micro-Click (-20 dB)",
            "climax": "sfx_ping_glass.mp3",
            "gain_offset_db": -14.0,
            "rule": "Đo non_speech_rms_dbfs trước khi mix: nếu RMS > -38 dBFS (đã có BGM gốc) TUYỆT ĐỐI KHÔNG chèn thêm BGM mới, chỉ đi Micro-SFX êm ở -20 dB.",
        },
        "overlay_physics": {
            "text_entry": "Tiêu đề kép Quầng Sáng Băng Ngọc (#1F42A6->#84FFF6) + Chữ ký trắng đè (WindSong) + Blur-Focus 18px->0px",
            "text_exit": "Blur-Focus Out (0.20s)",
            "card_entry": "Zoom tâm lý 1.00 -> 1.05 neo theo ánh mắt + J-cut/L-cut 0.25–0.40s",
            "bling_allowed": False,
        },
        "mandatory_rules": [
            "Áp cặp font chuẩn podcast_bds_title.py (magnesium_amsterdam / chetta_adventures / barlow_artful) kèm quầng sáng không chạm mép.",
            "Kiểm tra non_speech_rms_dbfs > -38 dBFS trước khi quyết định phối thêm BGM.",
            "Đối chiếu chính xác tên dự án, con số tài chính và giữ J-cut / L-cut 0.25–0.40s tự nhiên.",
        ],
    },
}

BRAND_ALIASES: dict[str, str] = {
    "htpm": "htpm",
    "hang thu": "htpm",
    "hang thu pharma": "htpm",
    "k6": "htpm",
    "k4": "htpm",
    "avpm": "avpm",
    "an vuong": "avpm",
    "an vuong pharma": "avpm",
    "bojomi": "avpm",
    "av protein": "avpm",
    "curcumilk": "avpm",
    "collamela": "avpm",
    "k5": "avpm",
    "viet han": "viethan",
    "viethan": "viethan",
    "thien trang": "viethan",
    "thientrang": "viethan",
    "kih": "viethan",
    "phong kham": "viethan",
    "y te": "viethan",
    "salon": "salon",
    "win hair": "salon",
    "win hair salon": "salon",
    "spa": "salon",
    "tham my vien": "salon",
    "dich vu": "salon",
    "khong gian": "salon",
    "bds": "bds",
    "bat dong san": "bds",
    "podcast": "bds",
    "podcast bds": "bds",
    "doanh nhan": "bds",
    "ms noi that": "bds",
    "tai chinh": "bds",
}


def strip_accents_lower(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    cleaned = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"[\s_\-]+", " ", cleaned).strip().lower()


def resolve_brand_profile(brand_input: str) -> dict:
    raw = unicodedata.normalize("NFC", brand_input).strip()
    if not raw:
        raise ValueError("--brand không được để trống.")
    norm = strip_accents_lower(raw)
    if norm in BRAND_ALIASES:
        return BRAND_PRESETS[BRAND_ALIASES[norm]]
    for alias, key in BRAND_ALIASES.items():
        if alias in norm or norm in alias:
            return BRAND_PRESETS[key]
    # Dự phòng cho nhãn hàng ngoài 5 preset mặc định
    return {
        "brand_key": re.sub(r"[^a-z0-9]+", "_", norm).strip("_") or "custom",
        "filename_prefix": raw,
        "display_name": raw,
        "industry": "Thương hiệu tùy chỉnh",
        "palette_5hex": ["#141820", "#1E3A8A", "#3B82F6", "#F59E0B", "#F8FAFC"],
        "color_roles": {
            "dark_anchor": "#141820",
            "primary_brand": "#1E3A8A",
            "support_trust": "#3B82F6",
            "accent_highlight": "#F59E0B",
            "light_surface": "#F8FAFC",
        },
        "gradient_preset": "custom_luxury_gradient",
        "text_gradient_5stop": "linear-gradient(90deg, #1E3A8A 0%, #3B82F6 28%, #FFFFFF 50%, #F59E0B 76%, #1E3A8A 100%)",
        "fonts": {
            "headline": "Montserrat-Black",
            "subhead": "BeVietnamPro-SemiBold",
            "script": "DancingScript-Bold",
        },
        "lut": "01_HTPM_Beauty_Rosy_Skin.cube",
        "voice_profile": "Giọng Chuyên Gia Chuẩn Studio",
        "target_lufs": -14.0,
        "true_peak_max_dbtp": -1.0,
        "recommended_asl_range_s": [1.4, 2.8],
        "sfx_palette": {
            "transition": "Whoosh - Gió lướt chữ nhẹ (Swoosh 02).mp3",
            "emphasis": "sfx_pop_clean.mp3",
            "detail": "sfx_click_soft.mp3",
            "climax": "sfx_ping_glass.mp3",
            "gain_offset_db": -11.0,
            "rule": "Dùng Tactile Micro-SFX -9 đến -14 dB dưới Voice; tránh tiếng nổ Boom rẻ tiền.",
        },
        "overlay_physics": {
            "text_entry": "Bidirectional Blur-Focus (18px->0px trong 0.26s)",
            "text_exit": "Blur-Focus Out (0->14px trong 0.20s)",
            "card_entry": "Drop-Bounce + Landing Ripple Ring",
            "bling_allowed": False,
        },
        "mandatory_rules": [
            "Khóa 5 Vùng Đen Cấm nếu xuất bản dọc 9:16 (1080x1920).",
            "Đặt tên tệp chuẩn `<YYMMDD> <Brand> <tên tiếng Việt có dấu> final.mp4`.",
        ],
    }


def normalize_hex_color(value: object, fallback: str = "#141820") -> str:
    if isinstance(value, str):
        candidate = value.strip().upper()
        if re.fullmatch(r"#[0-9A-F]{6}", candidate):
            return candidate
        if re.fullmatch(r"[0-9A-F]{6}", candidate):
            return "#" + candidate
    return fallback


def normalize_palette_5(raw_palette: object, fallback_palette: list[str] | None = None) -> list[str]:
    fb = fallback_palette or ["#141820", "#334155", "#64748B", "#F59E0B", "#F8FAFC"]
    colors: list[str] = []
    if isinstance(raw_palette, list):
        for item in raw_palette:
            colors.append(normalize_hex_color(item, fb[len(colors) % len(fb)]))
            if len(colors) == 5:
                break
    if not colors:
        colors = list(fb[:5])
    while len(colors) < 5:
        colors.append(colors[-1])
    return colors[:5]


def hex_luminance(hex_color: str) -> float:
    h = normalize_hex_color(hex_color).lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def hex_saturation(hex_color: str) -> float:
    h = normalize_hex_color(hex_color).lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    c_max, c_min = max(r, g, b), min(r, g, b)
    return 0.0 if c_max == 0 else (c_max - c_min) / c_max


def load_and_normalize_blueprint(path: Path) -> dict:
    raw_text = path.read_text(encoding="utf-8")
    data = json.loads(raw_text)
    if not isinstance(data, dict):
        raise ValueError("Blueprint JSON phải là object JSON hợp lệ.")
    shots_raw = data.get("shots")
    if not isinstance(shots_raw, list) or not shots_raw:
        raise ValueError("Blueprint thiếu danh sách `shots` hoặc danh sách rỗng.")

    video = data.get("video") if isinstance(data.get("video"), dict) else {}
    width = int(video.get("width") or 1080)
    height = int(video.get("height") or 1920)
    fps = float(video.get("fps") or 30.0)
    if fps <= 0:
        fps = 30.0

    normalized_shots: list[dict] = []
    running_t = 0.0
    for idx, shot in enumerate(shots_raw):
        if not isinstance(shot, dict):
            raise ValueError(f"Shot #{idx + 1} không phải object.")
        start_f = int(shot.get("start_frame", round(running_t * fps)))
        end_f = int(shot.get("end_frame", start_f + max(1, round(fps * 1.5))))
        start_s = float(shot.get("start_seconds", start_f / fps))
        if "end_seconds" in shot:
            end_s = float(shot["end_seconds"])
        elif "duration_seconds" in shot:
            end_s = start_s + float(shot["duration_seconds"])
        else:
            end_s = max(start_s + 0.04, end_f / fps)
        dur_s = float(shot.get("duration_seconds", max(0.04, end_s - start_s)))
        motion = str(shot.get("camera_motion") or "STATIC").strip().upper()
        if motion not in VALID_CAMERA_MOTIONS:
            motion = "STATIC"
        palette = normalize_palette_5(shot.get("dominant_hex_palette"))
        normalized_shots.append({
            "index": idx + 1,
            "start_frame": start_f,
            "end_frame": max(start_f + 1, end_f),
            "start_seconds": round(start_s, 6),
            "end_seconds": round(end_s, 6),
            "duration_seconds": round(max(0.04, dur_s), 6),
            "camera_motion": motion,
            "dominant_hex_palette": palette,
        })
        running_t = end_s

    total_duration = float(video.get("duration_seconds") or normalized_shots[-1]["end_seconds"])
    if total_duration <= 0:
        total_duration = sum(s["duration_seconds"] for s in normalized_shots)

    beat_grid = data.get("beat_grid_s")
    if not isinstance(beat_grid, list) or len(beat_grid) != len(normalized_shots):
        beat_grid = [s["start_seconds"] for s in normalized_shots]
    else:
        beat_grid = [round(float(x), 6) for x in beat_grid]

    shot_boundaries = data.get("shot_boundaries")
    if not isinstance(shot_boundaries, list):
        shot_boundaries = [
            {"frame": s["start_frame"], "time_s": s["start_seconds"]}
            for s in normalized_shots[1:]
        ]

    avg_asl = float(data.get("avg_asl_seconds") or (total_duration / len(normalized_shots)))
    cuts_per_min = float(data.get("cuts_per_minute") or (max(0, len(normalized_shots) - 1) * 60.0 / total_duration))

    return {
        "schema_version": int(data.get("schema_version") or 6),
        "video": {
            "width": width,
            "height": height,
            "fps": fps,
            "fps_fraction": str(video.get("fps_fraction") or f"{round(fps)}/1"),
            "frame_count": int(video.get("frame_count") or normalized_shots[-1]["end_frame"]),
            "duration_seconds": round(total_duration, 6),
            "timing_source": str(video.get("timing_source") or "frame_index_over_fps"),
            "source": str(video.get("source") or str(path)),
        },
        "avg_asl_seconds": round(avg_asl, 6),
        "cuts_per_minute": round(cuts_per_min, 3),
        "beat_grid_s": beat_grid,
        "shot_boundaries": shot_boundaries,
        "shots": normalized_shots,
    }


def extract_reference_global_palette(shots: list[dict]) -> list[str]:
    """Rút 5 màu HEX đại diện toàn video mẫu theo trọng số thời lượng."""
    weights: Counter[str] = Counter()
    for shot in shots:
        weight = max(0.1, float(shot["duration_seconds"]))
        for rank, color in enumerate(shot["dominant_hex_palette"]):
            weights[color] += weight * (5 - rank)
    ranked = [color for color, _ in weights.most_common()]
    return normalize_palette_5(ranked)


def map_shot_palette_to_brand(ref_palette: list[str], brand_profile: dict) -> dict:
    """Ánh xạ 5 màu HEX của từng shot mẫu sang 5 vai trò màu của thương hiệu mới."""
    brand_5 = brand_profile["palette_5hex"]
    # Sắp xếp bảng thương hiệu theo độ sáng tăng dần:
    # [0]=dark_anchor, [1..2]=mid/primary/support, [3]=accent, [4]=light_surface
    ordered_brand = sorted(brand_5, key=hex_luminance)
    # Tìm màu bão hòa cao nhất trong brand làm accent ưu tiên
    accent_color = brand_profile["color_roles"]["accent_highlight"]

    # Gắn vai trò theo độ sáng & độ bão hòa của shot gốc
    indexed = list(enumerate(ref_palette))
    by_luma = sorted(indexed, key=lambda item: hex_luminance(item[1]))
    darkest_idx = by_luma[0][0]
    lightest_idx = by_luma[-1][0]
    remaining = [item for item in indexed if item[0] not in (darkest_idx, lightest_idx)]
    by_sat = sorted(remaining, key=lambda item: hex_saturation(item[1]), reverse=True)

    slot_to_brand: dict[int, str] = {
        darkest_idx: brand_profile["color_roles"]["dark_anchor"],
        lightest_idx: brand_profile["color_roles"]["light_surface"],
    }
    mid_brand_pool = [
        accent_color,
        brand_profile["color_roles"]["primary_brand"],
        brand_profile["color_roles"]["support_trust"],
        ordered_brand[1],
        ordered_brand[2],
    ]
    for pos, (orig_idx, _) in enumerate(by_sat):
        slot_to_brand[orig_idx] = mid_brand_pool[pos % len(mid_brand_pool)]

    cloned_5 = [slot_to_brand[i] for i in range(5)]
    return {
        "reference_5hex": ref_palette,
        "cloned_brand_5hex": cloned_5,
        "ui_binding": {
            "background_dark": brand_profile["color_roles"]["dark_anchor"],
            "primary_accent": brand_profile["color_roles"]["primary_brand"],
            "secondary_trust": brand_profile["color_roles"]["support_trust"],
            "highlight_cta": accent_color,
            "foreground_light": brand_profile["color_roles"]["light_surface"],
        },
    }


def build_micro_sfx_timeline(shots: list[dict], brand_profile: dict) -> list[dict]:
    """Sinh lộ trình Micro-SFX chuẩn Full Studio (-110ms cho Whoosh, 0ms + +1 semitone cho Pop/Click)."""
    sfx_cfg = brand_profile["sfx_palette"]
    is_salon = brand_profile["brand_key"] == "salon"
    cues: list[dict] = []
    last_whoosh_t = -9.9
    burst_step = 0

    for idx, shot in enumerate(shots):
        t0 = shot["start_seconds"]
        dur = shot["duration_seconds"]

        # 1. Whoosh chuyển cảnh đặt sớm -110ms trước điểm cắt (trừ shot đầu ở 0s)
        if idx > 0 and (t0 - last_whoosh_t) >= 0.85:
            cue_t = round(max(0.0, t0 - 0.110), 3)
            cues.append({
                "shot_index": shot["index"],
                "cue_time_s": cue_t,
                "target_beat_s": round(t0, 3),
                "offset_ms": -110,
                "effect_type": "airy_whoosh",
                "sfx_file": sfx_cfg["transition"],
                "pitch_semitones": 0,
                "gain_offset_db": sfx_cfg["gain_offset_db"],
                "note": "Lướt dẫn chuyển cảnh trước cut 3 frames (-110ms).",
            })
            last_whoosh_t = t0

        # 2. Tactile Pop / Click / Swish đúng frame chạm chữ hoặc thẻ UI (0ms)
        if dur <= 1.65:
            burst_step = min(4, burst_step + 1)
        else:
            burst_step = 0

        is_hook = idx == 0 or t0 < 3.0
        is_last = idx == len(shots) - 1
        if is_last:
            eff_type = "soft_ping"
            sfx_file = sfx_cfg["climax"]
            pitch = 0
            note = "Chốt điểm chạm End-Card / CTA đúng frame 0ms."
        elif is_hook:
            eff_type = "swish" if is_salon else "pop"
            sfx_file = sfx_cfg["emphasis"]
            pitch = 0
            note = "Điểm nhấn chữ Hook 3s đầu (0ms trùng nhấn giọng)."
        elif burst_step > 0:
            eff_type = "swish" if is_salon else ("click" if burst_step % 2 == 0 else "pop")
            sfx_file = sfx_cfg["detail"] if eff_type == "click" else sfx_cfg["emphasis"]
            pitch = burst_step - 1
            note = f"Nhịp cắt nhanh liên hoàn — nâng +{pitch} semitone tránh đơn điệu."
        else:
            eff_type = "click"
            sfx_file = sfx_cfg["detail"]
            pitch = 0
            note = "Chạm nhãn thông tin / thẻ B-roll nhẹ (0ms)."

        cues.append({
            "shot_index": shot["index"],
            "cue_time_s": round(t0 + min(0.08, dur * 0.25), 3),
            "target_beat_s": round(t0 + min(0.08, dur * 0.25), 3),
            "offset_ms": 0,
            "effect_type": eff_type,
            "sfx_file": sfx_file,
            "pitch_semitones": pitch,
            "gain_offset_db": sfx_cfg["gain_offset_db"],
            "note": note,
        })

    return cues


def build_three_hooks(topic: str, brand_profile: dict) -> dict[str, str]:
    brand_name = brand_profile["display_name"]
    key = brand_profile["brand_key"]
    if key == "htpm":
        return {
            "pain_hook": f"Đừng bỏ qua dấu hiệu nhỏ này nếu chị em đang gặp vấn đề về {topic}!",
            "desire_hook": f"Bí quyết 3 bước nhẹ nhàng giúp cải thiện {topic} chuẩn chuyên gia {brand_name}.",
            "contrarian_hook": f"90% chị em đang hiểu sai khi tự xử lý {topic} tại nhà — xem hết 3 giây này!",
        }
    if key == "avpm":
        return {
            "pain_hook": f"Cơ thể đang báo động gì khi bạn liên tục gặp tình trạng liên quan tới {topic}?",
            "desire_hook": f"Thói quen 60 giây mỗi sáng cùng {brand_name} giúp tối ưu {topic} nhẹ bụng khỏe người.",
            "contrarian_hook": f"Không cần cầu kỳ tốn kém — chỉ 1 bước đúng cách cho {topic} mỗi ngày.",
        }
    if key == "viethan":
        return {
            "pain_hook": f"Âm thầm chịu đựng {topic} quá lâu? Đừng để biến chứng nặng mới đi kiểm tra!",
            "desire_hook": f"Trọn gói tầm soát & xử lý {topic} chuẩn y khoa quốc tế tại {brand_name} — ưu đãi hôm nay.",
            "contrarian_hook": f"Vì sao nhiều người điều trị {topic} mãi không dứt điểm? Lý do nằm ở bước chẩn đoán đầu tiên!",
        }
    if key == "salon":
        return {
            "pain_hook": f"Tóc khô xơ, mất nếp vì chọn sai quy trình {topic}? Nhìn sự khác biệt sau 1 buổi.",
            "desire_hook": f"Trải nghiệm không gian thư giãn & phục hồi {topic} chuẩn 5 sao tại {brand_name}.",
            "contrarian_hook": f"Không phải cứ đắt tiền mới đẹp — bí mật tạo độ bóng mượt cho {topic} nằm ở bước này!",
        }
    if key == "bds":
        return {
            "pain_hook": f"Sai lầm phổ biến khiến nhà đầu tư mất thanh khoản khi tiếp cận {topic} năm nay.",
            "desire_hook": f"3 chỉ số vàng giúp nhận diện cơ hội {topic} biên độ tăng trưởng bền vững.",
            "contrarian_hook": f"Số đông đang rời bỏ phân khúc {topic}, nhưng người làm nghề lâu năm lại âm thầm gom vì 1 lý do.",
        }
    return {
        "pain_hook": f"Vấn đề lớn nhất về {topic} mà đa số mọi người thường bỏ sót.",
        "desire_hook": f"Giải pháp trọn vẹn cho {topic} cùng {brand_name} chỉ trong vài bước đơn giản.",
        "contrarian_hook": f"Góc nhìn ngược đám đông về {topic} từ đội ngũ chuyên gia {brand_name}.",
    }


def classify_shot_act(idx: int, total_shots: int, start_s: float, total_duration: float) -> str:
    if idx == 0 or start_s < min(3.0, total_duration * 0.18):
        return "HOOK_OPEN"
    if idx == total_shots - 1 or (total_shots >= 4 and start_s >= total_duration * 0.80):
        return "CTA_END_CARD"
    progress = start_s / max(0.01, total_duration)
    if progress < 0.42:
        return "PROBLEM_CONTEXT"
    if progress < 0.70:
        return "MECHANISM_SOLUTION"
    return "PROOF_SHOWCASE"


def build_shot_story_beat(
    act: str,
    shot_idx: int,
    topic: str,
    brand_profile: dict,
    motion: str,
    duration_s: float,
) -> dict[str, str]:
    bkey = brand_profile["brand_key"]
    bname = brand_profile["display_name"]
    if act == "HOOK_OPEN":
        return {
            "visual_direction": f"Mở màn ấn tượng về '{topic}' ({motion}, {duration_s:.2f}s) — ánh mắt/chi tiết đắt giá giữ chân 3s đầu.",
            "narration_beat": f"Hook 3s: Chạm thẳng nỗi đau hoặc sự tò mò về {topic}.",
            "on_screen_text": f"{topic.upper()[:38]}",
        }
    if act == "PROBLEM_CONTEXT":
        return {
            "visual_direction": f"Bối cảnh đời thường / biểu hiện thực tế của {topic} ({motion}, {duration_s:.2f}s).",
            "narration_beat": f"Giải thích nguyên nhân gốc rễ khiến khán giả gặp khó khăn với {topic}.",
            "on_screen_text": "Nguyên nhân ít ai để ý",
        }
    if act == "MECHANISM_SOLUTION":
        if bkey == "htpm":
            visual_note = f"Cận cảnh thao tác tư vấn & chèn ảnh thật SP_*_CUTOUT.png của {bname} ({motion}, {duration_s:.2f}s)."
        elif bkey == "avpm":
            visual_note = f"Thao tác đời thường sáng rõ (0% kim tuyến): mở gói / đổ bột / thêm nước / khuấy đều với SKU_REF ({motion}, {duration_s:.2f}s)."
        elif bkey == "viethan":
            visual_note = f"Lưới Bento 5–6 ô B-roll phòng khám & thiết bị chuẩn quốc tế bật theo từng ý ({motion}, {duration_s:.2f}s)."
        elif bkey == "salon":
            visual_note = f"Khung hình không gian VIP & kỹ thuật viên thao tác tỉ mỉ slow-mo mượt ({motion}, {duration_s:.2f}s)."
        elif bkey == "bds":
            visual_note = f"Khung doanh nhân / sa bàn / biểu đồ dữ liệu kèm chữ ký băng ngọc ({motion}, {duration_s:.2f}s)."
        else:
            visual_note = f"Cận cảnh giải pháp và quy trình {topic} từ {bname} ({motion}, {duration_s:.2f}s)."
        return {
            "visual_direction": visual_note,
            "narration_beat": f"Trình bày cơ chế giải quyết {topic} với số liệu hoặc thao tác trực quan.",
            "on_screen_text": f"Giải pháp chuẩn {brand_profile['filename_prefix']}",
        }
    if act == "PROOF_SHOWCASE":
        return {
            "visual_direction": f"Bằng chứng thực tế / phản hồi / kết quả trước–sau của {topic} ({motion}, {duration_s:.2f}s).",
            "narration_beat": f"Chứng minh hiệu quả và sự an tâm khi đồng hành cùng {bname}.",
            "on_screen_text": "Kết quả kiểm chứng thực tế",
        }
    return {
        "visual_direction": f"End-card thương hiệu {bname} sạch thoáng đúng vùng an toàn ({motion}, {duration_s:.2f}s).",
        "narration_beat": f"CTA ngắn gọn mời khán giả lưu video / nhắn tin nhận tư vấn về {topic}.",
        "on_screen_text": f"Liên hệ {brand_profile['filename_prefix']} ngay",
    }


def classify_pace(dur_s: float, median_s: float) -> str:
    if dur_s < max(0.75, median_s * 0.80):
        return "FAST"
    if dur_s > max(2.20, median_s * 1.35):
        return "HOLD"
    return "MEDIUM"


def build_standard_filename(brand_prefix: str, topic: str, date_yymmdd: str) -> str:
    clean_topic = re.sub(r'[\\/:*?"<>|_]+', " ", unicodedata.normalize("NFC", topic)).strip()
    clean_topic = re.sub(r"\s+", " ", clean_topic)
    if clean_topic.isupper() and len(clean_topic) >= 6:
        clean_topic = clean_topic.lower()
    if clean_topic.lower().startswith(brand_prefix.lower() + " "):
        clean_topic = clean_topic[len(brand_prefix):].strip()
    return f"{date_yymmdd} {brand_prefix} {clean_topic} final.mp4"


def clone_episode_dna(
    blueprint: dict,
    topic: str,
    brand: str,
    date_yymmdd: str | None = None,
    aspect_override: str = "auto",
) -> dict:
    topic_clean = unicodedata.normalize("NFC", topic).strip()
    if not topic_clean:
        raise ValueError("--topic không được để trống.")
    brand_profile = resolve_brand_profile(brand)
    yymmdd = (date_yymmdd or datetime.date.today().strftime("%y%m%d")).strip()

    video = blueprint["video"]
    width, height = int(video["width"]), int(video["height"])
    if aspect_override == "9:16":
        width, height = 1080, 1920
    elif aspect_override == "16:9":
        width, height = 1920, 1080
    is_vertical = height > width
    orientation = "vertical_9x16" if is_vertical else ("horizontal_16x9" if width > height else "square_1x1")

    shots = blueprint["shots"]
    durations = sorted(s["duration_seconds"] for s in shots)
    mid = len(durations) // 2
    median_asl = durations[mid] if len(durations) % 2 else (durations[mid - 1] + durations[mid]) / 2.0

    motion_counts = Counter(s["camera_motion"] for s in shots)
    ref_global_5hex = extract_reference_global_palette(shots)
    sfx_timeline = build_micro_sfx_timeline(shots, brand_profile)

    sfx_by_shot: dict[int, list[dict]] = {}
    for cue in sfx_timeline:
        sfx_by_shot.setdefault(cue["shot_index"], []).append(cue)

    pace_wave: list[str] = []
    cloned_shots: list[dict] = []
    total_dur = float(video["duration_seconds"])

    for idx, shot in enumerate(shots):
        pace_tag = classify_pace(shot["duration_seconds"], median_asl)
        pace_wave.append(pace_tag)
        act = classify_shot_act(idx, len(shots), shot["start_seconds"], total_dur)
        motion = shot["camera_motion"]
        palette_map = map_shot_palette_to_brand(shot["dominant_hex_palette"], brand_profile)
        story = build_shot_story_beat(act, idx + 1, topic_clean, brand_profile, motion, shot["duration_seconds"])
        safe_box = SAFE_ZONE_9X16["safe_upper_box"] if act == "HOOK_OPEN" else SAFE_ZONE_9X16["safe_lower_box"]

        cloned_shots.append({
            "shot_index": shot["index"],
            "act": act,
            "start_frame": shot["start_frame"],
            "end_frame": shot["end_frame"],
            "start_seconds": shot["start_seconds"],
            "end_seconds": shot["end_seconds"],
            "duration_seconds": shot["duration_seconds"],
            "pace_tag": pace_tag,
            "camera_motion": motion,
            "motion_execution": CAMERA_EXECUTION_MAP.get(motion, CAMERA_EXECUTION_MAP["STATIC"]),
            "color_palette": palette_map,
            "visual_direction": story["visual_direction"],
            "narration_beat": story["narration_beat"],
            "on_screen_text": story["on_screen_text"],
            "text_safe_box_px": safe_box if is_vertical else {"x": [96, 1824], "y": [84, 996]},
            "micro_sfx_cues": sfx_by_shot.get(shot["index"], []),
        })

    # Kiểm tra cảnh báo nhịp cắt theo đặc thù nhãn hàng (ví dụ An Vượng 1.8s-2.7s)
    min_brand_asl, max_brand_asl = brand_profile["recommended_asl_range_s"]
    pacing_advisories: list[str] = []
    if blueprint["avg_asl_seconds"] < min_brand_asl:
        pacing_advisories.append(
            f"Nhịp mẫu ({blueprint['avg_asl_seconds']:.2f}s/shot) nhanh hơn ngưỡng khuyến nghị của {brand_profile['filename_prefix']} ({min_brand_asl:.1f}–{max_brand_asl:.1f}s); giữ nguyên nhịp cắt khi dựng remix hoặc gộp đôi các cut < 1.0s nếu cần thoại rõ."
        )
    elif blueprint["avg_asl_seconds"] > max_brand_asl:
        pacing_advisories.append(
            f"Nhịp mẫu ({blueprint['avg_asl_seconds']:.2f}s/shot) chậm hơn mức chuẩn {brand_profile['filename_prefix']} ({min_brand_asl:.1f}–{max_brand_asl:.1f}s); bổ sung B-roll cắt xen ở các shot > 2.8s để giữ giữ chân người xem."
        )
    else:
        pacing_advisories.append(
            f"Nhịp mẫu ({blueprint['avg_asl_seconds']:.2f}s/shot) nằm trọn trong dải tối ưu của {brand_profile['filename_prefix']} ({min_brand_asl:.1f}–{max_brand_asl:.1f}s)."
        )

    final_filename = build_standard_filename(brand_profile["filename_prefix"], topic_clean, yymmdd)
    delivery_rel_path = f"Ngang\\{final_filename}" if (not is_vertical and width > height) else final_filename

    return {
        "schema_version": 7,
        "tool": "episode_dna_cloner.py",
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "episode_meta": {
            "topic": topic_clean,
            "brand_key": brand_profile["brand_key"],
            "brand_name": brand_profile["display_name"],
            "industry": brand_profile["industry"],
            "target_canvas": {
                "width": width,
                "height": height,
                "orientation": orientation,
                "fps": video["fps"],
                "fps_fraction": video["fps_fraction"],
                "total_duration_seconds": total_dur,
            },
            "standard_final_filename": final_filename,
            "standard_delivery_relative_path": delivery_rel_path,
        },
        "source_blueprint": {
            "source_video": video["source"],
            "shot_count": len(shots),
            "duration_seconds": total_dur,
            "avg_asl_seconds": blueprint["avg_asl_seconds"],
            "median_asl_seconds": round(median_asl, 6),
            "cuts_per_minute": blueprint["cuts_per_minute"],
        },
        "cloned_dna": {
            "pacing_dna": {
                "avg_asl_seconds": blueprint["avg_asl_seconds"],
                "median_asl_seconds": round(median_asl, 6),
                "min_shot_seconds": round(durations[0], 6),
                "max_shot_seconds": round(durations[-1], 6),
                "cuts_per_minute": blueprint["cuts_per_minute"],
                "beat_grid_s": blueprint["beat_grid_s"],
                "shot_boundaries": blueprint["shot_boundaries"],
                "wave_pattern": pace_wave,
                "advisories": pacing_advisories,
            },
            "camera_motion_dna": {
                "distribution": dict(motion_counts),
                "dominant_motion": motion_counts.most_common(1)[0][0],
                "sequence": [s["camera_motion"] for s in shots],
            },
            "color_palette_dna": {
                "reference_global_5hex": ref_global_5hex,
                "brand_5hex": brand_profile["palette_5hex"],
                "color_roles": brand_profile["color_roles"],
                "gradient_preset": brand_profile["gradient_preset"],
                "text_gradient_5stop": brand_profile["text_gradient_5stop"],
                "recommended_fonts": brand_profile["fonts"],
                "recommended_lut": brand_profile["lut"],
            },
            "micro_sfx_dna": {
                "total_cues": len(sfx_timeline),
                "banned_files": [BANNED_SFX_FILE],
                "sfx_palette": brand_profile["sfx_palette"],
                "voice_profile": brand_profile["voice_profile"],
                "target_lufs": brand_profile["target_lufs"],
                "true_peak_max_dbtp": brand_profile["true_peak_max_dbtp"],
                "cues": sfx_timeline,
            },
            "overlay_physics": brand_profile["overlay_physics"],
            "safe_zone_9x16": SAFE_ZONE_9X16 if is_vertical else None,
        },
        "episode_outline": {
            "hook_options_3s": build_three_hooks(topic_clean, brand_profile),
            "mandatory_brand_rules": brand_profile["mandatory_rules"],
            "shot_count": len(cloned_shots),
            "shots": cloned_shots,
        },
    }


def write_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, suffix=".tmp", delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
        tmp_path.replace(path)
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def self_test() -> None:
    sample_blueprint = {
        "schema_version": 6,
        "video": {
            "width": 1080,
            "height": 1920,
            "fps": 30.0,
            "fps_fraction": "30/1",
            "frame_count": 300,
            "duration_seconds": 10.0,
            "timing_source": "frame_index_over_fps",
            "source": "synthetic_ref_9x16.mp4",
        },
        "shot_boundaries": [
            {"frame": 36, "time_s": 1.2},
            {"frame": 78, "time_s": 2.6},
            {"frame": 168, "time_s": 5.6},
            {"frame": 240, "time_s": 8.0},
        ],
        "avg_asl_seconds": 2.0,
        "cuts_per_minute": 24.0,
        "beat_grid_s": [0.0, 1.2, 2.6, 5.6, 8.0],
        "shots": [
            {
                "start_frame": 0, "end_frame": 36, "start_seconds": 0.0, "end_seconds": 1.2,
                "duration_seconds": 1.2, "camera_motion": "PUSH_IN",
                "dominant_hex_palette": ["#10141C", "#2A3446", "#E11D48", "#FACC15", "#F8FAFC"],
            },
            {
                "start_frame": 36, "end_frame": 78, "start_seconds": 1.2, "end_seconds": 2.6,
                "duration_seconds": 1.4, "camera_motion": "PAN_LEFT",
                "dominant_hex_palette": ["#121820", "#334155", "#0EA5E9", "#FDE047", "#FFFFFF"],
            },
            {
                "start_frame": 78, "end_frame": 168, "start_seconds": 2.6, "end_seconds": 5.6,
                "duration_seconds": 3.0, "camera_motion": "STATIC",
                "dominant_hex_palette": ["#18181B", "#3F3F46", "#10B981", "#F59E0B", "#F4F4F5"],
            },
            {
                "start_frame": 168, "end_frame": 240, "start_seconds": 5.6, "end_seconds": 8.0,
                "duration_seconds": 2.4, "camera_motion": "PUSH_IN",
                "dominant_hex_palette": ["#0F172A", "#1E293B", "#38BDF8", "#FBBF24", "#E2E8F0"],
            },
            {
                "start_frame": 240, "end_frame": 300, "start_seconds": 8.0, "end_seconds": 10.0,
                "duration_seconds": 2.0, "camera_motion": "PULL_OUT",
                "dominant_hex_palette": ["#111827", "#374151", "#EC4899", "#FDE68A", "#F9FAFB"],
            },
        ],
    }

    with TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        bp_path = tmp / "reverse_blueprint.json"
        write_json_atomic(bp_path, sample_blueprint)
        loaded = load_and_normalize_blueprint(bp_path)
        assert len(loaded["shots"]) == 5

        for brand_name, expected_key in [
            ("HTPM", "htpm"),
            ("An Vượng", "avpm"),
            ("Việt Hàn", "viethan"),
            ("Salon", "salon"),
            ("BĐS", "bds"),
        ]:
            out_path = tmp / f"cloned_{expected_key}.json"
            result = clone_episode_dna(
                loaded,
                topic="Giải pháp tối ưu chất lượng dịch vụ cao cấp",
                brand=brand_name,
                date_yymmdd="261128",
                aspect_override="auto",
            )
            write_json_atomic(out_path, result)
            parsed = json.loads(out_path.read_text(encoding="utf-8"))
            assert parsed["episode_meta"]["brand_key"] == expected_key
            assert parsed["cloned_dna"]["camera_motion_dna"]["sequence"] == [
                "PUSH_IN", "PAN_LEFT", "STATIC", "PUSH_IN", "PULL_OUT"
            ]
            assert len(parsed["cloned_dna"]["color_palette_dna"]["brand_5hex"]) == 5
            assert all(
                len(s["color_palette"]["cloned_brand_5hex"]) == 5
                and all(c.startswith("#") and len(c) == 7 for c in s["color_palette"]["cloned_brand_5hex"])
                for s in parsed["episode_outline"]["shots"]
            )
            assert parsed["cloned_dna"]["micro_sfx_dna"]["total_cues"] >= 5
            assert all(
                cue["sfx_file"] != BANNED_SFX_FILE
                for cue in parsed["cloned_dna"]["micro_sfx_dna"]["cues"]
            )
            assert parsed["cloned_dna"]["safe_zone_9x16"] is not None
            assert parsed["episode_meta"]["standard_final_filename"].startswith("261128 ")
            assert parsed["episode_meta"]["standard_final_filename"].endswith(" final.mp4")

        # Kiểm tra bản ngang 16:9 định tuyến vào Ngang\
        horiz = clone_episode_dna(loaded, topic="TVC không gian mới", brand="Salon", date_yymmdd="261128", aspect_override="16:9")
        assert horiz["episode_meta"]["target_canvas"]["orientation"] == "horizontal_16x9"
        assert horiz["episode_meta"]["standard_delivery_relative_path"].startswith("Ngang\\")
        assert horiz["cloned_dna"]["safe_zone_9x16"] is None

    print("SELF_TEST_OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blueprint-json", type=Path, help="Đường dẫn tới reverse_blueprint.json từ video_dna_reverse_engineer.py.")
    parser.add_argument("--topic", type=str, help="Chủ đề tập phim mới.")
    parser.add_argument("--brand", type=str, help="Nhãn hàng mục tiêu (HTPM, An Vượng, Việt Hàn, Salon, BĐS, ...).")
    parser.add_argument("--out-json", type=Path, help="Tệp JSON dàn ý tập phim đầu ra. Mặc định in ra stdout.")
    parser.add_argument("--date", type=str, default=None, help="Ngày YYMMDD dùng gợi ý tên file Final (mặc định hôm nay).")
    parser.add_argument("--aspect-ratio", choices=("auto", "9:16", "16:9"), default="auto", help="Khung hình mục tiêu (mặc định lấy từ blueprint).")
    parser.add_argument("--self-test", action="store_true", help="Chạy kiểm thử nội bộ với 5 nhãn hàng chuẩn.")
    args = parser.parse_args()

    if args.self_test:
        self_test()
        return 0

    if not args.blueprint_json or not args.topic or not args.brand:
        parser.error("Cần truyền đủ --blueprint-json, --topic và --brand (hoặc dùng --self-test).")

    bp_path = args.blueprint_json.resolve()
    if not bp_path.is_file():
        parser.error(f"Không tìm thấy blueprint JSON: {bp_path}")

    try:
        blueprint = load_and_normalize_blueprint(bp_path)
        cloned = clone_episode_dna(
            blueprint=blueprint,
            topic=args.topic,
            brand=args.brand,
            date_yymmdd=args.date,
            aspect_override=args.aspect_ratio,
        )
        if args.out_json:
            out_path = args.out_json.resolve()
            if out_path == bp_path:
                parser.error("--out-json phải khác --blueprint-json.")
            write_json_atomic(out_path, cloned)
            print(json.dumps({
                "status": "OK",
                "out_json": str(out_path),
                "brand": cloned["episode_meta"]["brand_name"],
                "shots": cloned["episode_outline"]["shot_count"],
                "avg_asl_seconds": cloned["cloned_dna"]["pacing_dna"]["avg_asl_seconds"],
                "micro_sfx_cues": cloned["cloned_dna"]["micro_sfx_dna"]["total_cues"],
                "standard_final_filename": cloned["episode_meta"]["standard_final_filename"],
            }, ensure_ascii=False))
        else:
            sys.stdout.write(json.dumps(cloned, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"EPISODE_CLONER_ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
