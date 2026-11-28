#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Công Cụ Kiểm Định Gói Xuất Bản Đa Nền Tảng V7 Tối Thượng (`platform_delivery_validator.py`)
Thuộc Bộ Kỹ Năng thứ 47: `multi-platform-publish-matrix` (Full Studio V7).

Chức năng:
  1. Quét đệ quy thư mục thành phẩm (`--dir`) để kiểm định 100% tệp `.mp4`.
  2. Kiểm tra quy chuẩn đặt tên bắt buộc: `<YYMMDD> <Thương hiệu> <tên tiếng Việt có dấu> final.mp4`
     (chặn triệt để dấu gạch dưới `_FINAL.mp4`, sai ngày YYMMDD, sai mã thương hiệu, thiếu dấu tiếng Việt, IN HOA toàn bộ).
  3. Kiểm tra chứng nhận kiểm duyệt `<file.mp4>.qc_pass.json` trạng thái `PASS`, `auditor_verified=true`
     và đối chiếu dấu vân tay forensic (`file_size` + `sha256_head_tail` 64KB đầu + 64KB cuối giống `video_qc_gate.py`).
  4. Kiểm tra định hướng khung hình qua `ffprobe` (có fallback sang `.qc_audit.json` / `.qc_pass.json`),
     bắt buộc mọi bản ngang `16:9` nằm trong thư mục con `Ngang\\` và cấm bản dọc `9:16` đặt nhầm vào `Ngang\\`.
  5. Đối chiếu ngưỡng âm lượng mục tiêu (`-14.0 LUFS` cho nội dung hữu cơ / `16:9` / TV Showroom;
     `-11.0 LUFS` cho Reels Ads chuyển đổi) và đánh giá ma trận sẵn sàng cho 5 kênh:
     TikTok, Facebook Reels, YouTube Shorts, YouTube 16:9 (`Ngang\\`), Màn hình TV Showroom (`Ngang\\`).
  6. Tự động sinh bộ Caption + Hashtags + Tags chuẩn SEO theo từng nền tảng (`--generate-captions`).
  7. Tích hợp `--self-test` kiểm thử toàn diện 10 kịch bản thực tế và in `SELF_TEST_OK`.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unicodedata


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# =============================================================================
# 1. MA TRẬN THÔNG SỐ KỸ THUẬT 5 KÊNH XUẤT BẢN (V7 TỐI THƯỢNG)
# =============================================================================

SAFE_ZONE_9X16 = {
    "canvas": "1080x1920",
    "top_forbidden_y": [0, 248],
    "bottom_forbidden_y": [1548, 1920],
    "left_forbidden_x": [0, 52],
    "right_upper_forbidden_x": [1026, 1080],
    "right_lower_interaction_x": [886, 1080],
    "right_lower_y_range": [860, 1548],
    "safe_upper_box": {"x": [54, 1024], "y": [250, 860]},
    "safe_lower_box": {"x": [54, 884], "y": [860, 1545]},
}

PLATFORM_MATRIX: dict[str, dict] = {
    "tiktok": {
        "display_name": "TikTok",
        "orientation": "vertical",
        "aspect_ratio": "9:16",
        "target_ratio": 9.0 / 16.0,
        "recommended_resolution": "1080x1920",
        "fps_allowed": [24, 25, 30, 60],
        "lufs_organic": -14.0,
        "lufs_ads": -11.0,
        "max_true_peak_organic": -1.0,
        "max_true_peak_ads": -0.8,
        "max_duration_sec": 180.0,
        "sweet_spot_duration_sec": [15.0, 90.0],
        "require_ngang_folder": False,
        "safe_zone_required": True,
    },
    "facebook_reels": {
        "display_name": "Facebook Reels",
        "orientation": "vertical",
        "aspect_ratio": "9:16",
        "target_ratio": 9.0 / 16.0,
        "recommended_resolution": "1080x1920",
        "fps_allowed": [24, 25, 30, 60],
        "lufs_organic": -14.0,
        "lufs_ads": -11.0,
        "max_true_peak_organic": -1.0,
        "max_true_peak_ads": -0.8,
        "max_duration_sec": 90.0,
        "sweet_spot_duration_sec": [30.0, 60.0],
        "require_ngang_folder": False,
        "safe_zone_required": True,
    },
    "youtube_shorts": {
        "display_name": "YouTube Shorts",
        "orientation": "vertical",
        "aspect_ratio": "9:16",
        "target_ratio": 9.0 / 16.0,
        "recommended_resolution": "1080x1920",
        "fps_allowed": [24, 25, 30, 60],
        "lufs_organic": -14.0,
        "lufs_ads": -14.0,
        "max_true_peak_organic": -1.0,
        "max_true_peak_ads": -1.0,
        "max_duration_sec": 180.0,
        "sweet_spot_duration_sec": [15.0, 60.0],
        "require_ngang_folder": False,
        "safe_zone_required": True,
    },
    "youtube_16x9": {
        "display_name": "YouTube 16:9 (Ngang\\)",
        "orientation": "horizontal",
        "aspect_ratio": "16:9",
        "target_ratio": 16.0 / 9.0,
        "recommended_resolution": "1920x1080",
        "fps_allowed": [24, 25, 30, 60],
        "lufs_organic": -14.0,
        "lufs_ads": -14.0,
        "max_true_peak_organic": -1.0,
        "max_true_peak_ads": -1.0,
        "max_duration_sec": 7200.0,
        "sweet_spot_duration_sec": [60.0, 900.0],
        "require_ngang_folder": True,
        "safe_zone_required": False,
    },
    "tv_showroom": {
        "display_name": "Màn hình TV Showroom (Ngang\\)",
        "orientation": "horizontal",
        "aspect_ratio": "16:9",
        "target_ratio": 16.0 / 9.0,
        "recommended_resolution": "1920x1080",
        "fps_allowed": [24, 25, 30],
        "lufs_organic": -14.0,
        "lufs_ads": -14.0,
        "max_true_peak_organic": -1.0,
        "max_true_peak_ads": -1.0,
        "max_duration_sec": 1800.0,
        "sweet_spot_duration_sec": [60.0, 360.0],
        "require_ngang_folder": True,
        "safe_zone_required": False,
        "subtitle_min_px": 43,
        "max_h264_level": 42,
    },
}


# =============================================================================
# 2. DANH MỤC THƯƠNG HIỆU CHUẨN FULL STUDIO & HỒ SƠ SEO
# =============================================================================

BRAND_ALIAS_MAP: dict[str, str] = {
    "htpm": "HTPM",
    "hang thu": "HTPM",
    "hang thu pharma": "HTPM",
    "hằng thu pharma": "HTPM",
    "avpm": "AVPM",
    "an vuong": "AVPM",
    "an vuong pharma": "AVPM",
    "an vượng pharma": "AVPM",
    "bojomi": "BOJOMI",
    "k4": "K4",
    "me chong nang dau": "K4",
    "k5": "K5",
    "phim an vuong": "K5",
    "f20": "F20",
    "skanest": "F20",
    "feelchicken": "Feel Chicken",
    "feel chicken": "Feel Chicken",
    "ms_noithat": "MS Nội Thất",
    "ms noithat": "MS Nội Thất",
    "ms noi that": "MS Nội Thất",
    "ms nội thất": "MS Nội Thất",
    "viethan": "Việt Hàn",
    "viet han": "Việt Hàn",
    "việt hàn": "Việt Hàn",
    "kih": "Việt Hàn",
    "thientrang": "Thiện Trang",
    "thien trang": "Thiện Trang",
    "thiện trang": "Thiện Trang",
}

KNOWN_BRAND_PREFIXES: tuple[str, ...] = tuple(
    sorted(set(BRAND_ALIAS_MAP.values()), key=len, reverse=True)
)

ADS_DEFAULT_BRANDS: frozenset[str] = frozenset({"Việt Hàn", "Thiện Trang"})

ADS_TITLE_KEYWORDS: tuple[str, ...] = (
    "ưu đãi",
    "miễn phí",
    "tài trợ",
    "khuyến mãi",
    "giảm giá",
    "gói khám",
    "tầm soát",
    "giữ suất",
    "trọn gói",
    "đăng ký ngay",
    "chuyển đổi",
    "bán hàng",
    "flash sale",
    "0đ",
    "ads",
)

BRAND_SEO_PROFILES: dict[str, dict] = {
    "HTPM": {
        "full_name": "Hằng Thu Pharma",
        "niche": "chăm sóc sức khỏe và sắc đẹp phụ nữ",
        "core_hashtags": ["#HangThuPharma", "#HTPM", "#ChamSocPhuNu", "#SucKhoePhuNu"],
        "cta_short": "Lưu lại video để áp dụng mỗi ngày và bình luận nếu bạn cần tư vấn chi tiết hơn.",
        "cta_reels": "Nhắn tin ngay cho Hằng Thu Pharma để được chuyên gia tư vấn đúng liệu trình phù hợp.",
        "cta_youtube": "Đăng ký kênh Hằng Thu Pharma để cập nhật thêm kiến thức chăm sóc sức khỏe và sắc đẹp chuẩn khoa học.",
        "contact": "Hằng Thu Pharma — Chăm sóc sức khỏe và sắc đẹp chủ động",
    },
    "AVPM": {
        "full_name": "An Vượng Pharma",
        "niche": "giải pháp chăm sóc sức khỏe chủ động từ dược sĩ",
        "core_hashtags": ["#AnVuongPharma", "#AVPM", "#SucKhoeChuDong", "#DuocSiTuVan"],
        "cta_short": "Lưu video này lại và để lại câu hỏi dưới bình luận để được dược sĩ giải đáp.",
        "cta_reels": "Nhắn tin cho An Vượng Pharma để nhận tư vấn chăm sóc sức khỏe phù hợp từng thể trạng.",
        "cta_youtube": "Đăng ký kênh An Vượng Pharma để theo dõi chuỗi chia sẻ chăm sóc sức khỏe mỗi ngày.",
        "contact": "An Vượng Pharma — Đồng hành cùng sức khỏe gia đình Việt",
    },
    "BOJOMI": {
        "full_name": "BOJOMI · An Vượng Pharma",
        "niche": "chăm sóc sức khỏe và làm đẹp cùng chuyên gia",
        "core_hashtags": ["#BOJOMI", "#AnVuongPharma", "#SucKhoeChuDong", "#ChamSocCoThe"],
        "cta_short": "Lưu video và bình luận ngay để được chuyên gia tư vấn cụ thể.",
        "cta_reels": "Nhắn tin ngay để tìm hiểu chi tiết liệu trình BOJOMI chuẩn hãng.",
        "cta_youtube": "Đăng ký kênh để cập nhật các kiến thức chăm sóc sức khỏe chuyên sâu cùng BOJOMI.",
        "contact": "BOJOMI — Phân phối chính hãng cùng An Vượng Pharma",
    },
    "Việt Hàn": {
        "full_name": "Phòng khám Đa khoa Quốc tế Việt Hàn",
        "niche": "khám tầm soát và chăm sóc sức khỏe y khoa chuẩn quốc tế tại Nha Trang",
        "core_hashtags": ["#DaKhoaQuocTeVietHan", "#PhongKhamNhaTrang", "#TamSoatSucKhoe", "#SucKhoeGiaDinh"],
        "cta_short": "Bình luận hoặc liên hệ 0779.36.36.79 để được đặt lịch khám nhanh chóng.",
        "cta_reels": "Nhắn tin ngay hoặc gọi Hotline 0779.36.36.79 để giữ suất khám tại 36 Phan Chu Trinh, Nha Trang.",
        "cta_youtube": "Liên hệ Phòng khám Đa khoa Quốc tế Việt Hàn — 36 Phan Chu Trinh, Nha Trang | Hotline: 0779.36.36.79.",
        "contact": "Phòng khám Đa khoa Quốc tế Việt Hàn | 36 Phan Chu Trinh, Nha Trang | Hotline: 0779.36.36.79",
    },
    "Thiện Trang": {
        "full_name": "Phòng khám Đa khoa Thiện Trang",
        "niche": "chăm sóc sức khỏe cộng đồng và khám đa khoa tại Nha Trang",
        "core_hashtags": ["#DaKhoaThienTrang", "#PhongKhamNhaTrang", "#TamSoatSucKhoe", "#ChamSocSucKhoe"],
        "cta_short": "Liên hệ Hotline 0779.36.36.79 hoặc bình luận để được tư vấn gói khám phù hợp.",
        "cta_reels": "Nhắn tin ngay hoặc gọi 0779.36.36.79 để đặt lịch tại 85 Nguyễn Trãi, Nha Trang.",
        "cta_youtube": "Liên hệ Phòng khám Đa khoa Thiện Trang — 85 Nguyễn Trãi, Nha Trang | Hotline: 0779.36.36.79.",
        "contact": "Phòng khám Đa khoa Thiện Trang | 85 Nguyễn Trãi, Nha Trang | Hotline: 0779.36.36.79",
    },
    "Feel Chicken": {
        "full_name": "Feel Chicken",
        "niche": "ẩm thực gà rán giòn rụm và trải nghiệm ăn ngon",
        "core_hashtags": ["#FeelChicken", "#GaRanGionRum", "#AmThucNgon", "#ReviewDoAn"],
        "cta_short": "Tag ngay hội bạn thân cùng đi thưởng thức tại Feel Chicken hôm nay.",
        "cta_reels": "Nhắn tin ngay cho Feel Chicken để đặt món nóng giòn giao tận nơi.",
        "cta_youtube": "Đăng ký kênh Feel Chicken để khám phá thực đơn mới và ưu đãi hấp dẫn.",
        "contact": "Feel Chicken — Ngon giòn từng miếng",
    },
    "MS Nội Thất": {
        "full_name": "MS Nội Thất",
        "niche": "thiết kế và thi công không gian nội thất cao cấp",
        "core_hashtags": ["#MSNoiThat", "#ThietKeNoiThat", "#ThiCongNoiThat", "#KhongGianSong"],
        "cta_short": "Lưu lại mẫu không gian này và bình luận để nhận tư vấn bố trí mặt bằng.",
        "cta_reels": "Nhắn tin ngay cho MS Nội Thất để nhận bản vẽ ý tưởng và báo giá thi công trọn gói.",
        "cta_youtube": "Đăng ký kênh MS Nội Thất để xem thêm các công trình hoàn thiện thực tế và giải pháp tối ưu không gian.",
        "contact": "MS Nội Thất — Thiết kế & Thi công nội thất cao cấp",
    },
    "F20": {
        "full_name": "F20 × Yến Sào SKANEST",
        "niche": "dinh dưỡng yến sào cao cấp bồi bổ sức khỏe",
        "core_hashtags": ["#F20", "#YenSaoSKANEST", "#DinhDuongCaoCap", "#QuaTangSucKhoe"],
        "cta_short": "Lưu lại bí quyết bồi bổ sức khỏe mỗi ngày cùng F20 × SKANEST.",
        "cta_reels": "Nhắn tin ngay để được tư vấn dòng yến sào chuẩn vị phù hợp cho cả gia đình.",
        "cta_youtube": "Đăng ký kênh F20 × Yến Sào SKANEST để cập nhật kiến thức dinh dưỡng chuẩn chất lượng.",
        "contact": "F20 × Yến Sào SKANEST — Tinh hoa dinh dưỡng chăm sóc sức khỏe",
    },
    "K4": {
        "full_name": "Series Mẹ Chồng Nàng Dâu",
        "niche": "phim ngắn gia đình và bài học ứng xử đời thường",
        "core_hashtags": ["#MeChongNangDau", "#PhimNganGiaDinh", "#CauChuyenDoiSong", "#TamLyGiaDinh"],
        "cta_short": "Bạn nghĩ sao về tình huống này? Để lại góc nhìn của bạn dưới phần bình luận nhé.",
        "cta_reels": "Theo dõi trang để đón xem tập tiếp theo của chuỗi phim ngắn gia đình.",
        "cta_youtube": "Đăng ký kênh và bật chuông để không bỏ lỡ các tập phim ngắn gia đình mới nhất.",
        "contact": "Series Phim Ngắn Gia Đình K4",
    },
    "K5": {
        "full_name": "Series Phim An Vượng",
        "niche": "câu chuyện đời sống và thông điệp sức khỏe nhân văn",
        "core_hashtags": ["#PhimAnVuong", "#CauChuyenDoiSong", "#PhimNganYNghia", "#SucKhoeGiaDinh"],
        "cta_short": "Chia sẻ cảm nhận của bạn ở phần bình luận và gửi video này cho người thân nhé.",
        "cta_reels": "Theo dõi trang để xem trọn bộ chuỗi câu chuyện đời sống đầy cảm xúc.",
        "cta_youtube": "Đăng ký kênh để theo dõi các tập phim ngắn giàu cảm xúc và bài học cuộc sống.",
        "contact": "Series Phim An Vượng K5",
    },
}

VIET_DIACRITIC_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ]"
)

STOP_WORDS: frozenset[str] = frozenset({
    "va", "cua", "cho", "tai", "voi", "trong", "nhung", "cac", "mot", "hai", "ba",
    "la", "co", "duoc", "khi", "tu", "den", "ve", "nhu", "de", "ban", "video",
    "final", "ngang", "doc", "clip", "tap", "phan", "ngay", "thang", "nam", "nay",
    "thi", "ma", "hay", "cung", "rat", "khong", "nen", "can", "bi", "se", "da",
})

DATE_FOLDER_RE = re.compile(r"^\d{6}\s*-\s*Ngày\s+\d{2}\.\d{2}\.\d{4}$", re.IGNORECASE)


# =============================================================================
# 3. HÀM TIỆN ÍCH CHUẨN HÓA TIẾNG VIỆT, DẤU VÂN TAY & ĐỌC STREAM
# =============================================================================

def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


def strip_diacritics(text: str) -> str:
    text = nfc(text).replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def normalize_brand(raw_brand: str | None) -> str | None:
    if not raw_brand or not raw_brand.strip():
        return None
    cleaned = re.sub(r"\s+", " ", nfc(raw_brand).strip())
    key_exact = cleaned.lower()
    key_ascii = strip_diacritics(cleaned).lower()
    if key_exact in BRAND_ALIAS_MAP:
        return BRAND_ALIAS_MAP[key_exact]
    if key_ascii in BRAND_ALIAS_MAP:
        return BRAND_ALIAS_MAP[key_ascii]
    return cleaned


def has_vietnamese_diacritics(text: str) -> bool:
    return bool(VIET_DIACRITIC_RE.search(nfc(text)))


def file_fingerprint(path: Path) -> dict[str, object]:
    """Khớp 100% thuật toán `video_qc_gate.py`: SHA-256 của 64KB đầu + 64KB cuối (khi > 128KB)."""
    size = path.stat().st_size
    h = hashlib.sha256()
    with path.open("rb") as f:
        h.update(f.read(65536))
        if size > 131072:
            f.seek(max(0, size - 65536))
            h.update(f.read(65536))
    return {
        "file_size": size,
        "sha256_head_tail": h.hexdigest(),
    }


def _parse_fps(rate_str: str | None) -> float | None:
    if not rate_str or rate_str in ("0/0", "N/A"):
        return None
    try:
        if "/" in rate_str:
            num, den = rate_str.split("/", 1)
            den_f = float(den)
            if den_f <= 0:
                return None
            return round(float(num) / den_f, 2)
        return round(float(rate_str), 2)
    except Exception:
        return None


def _extract_rotation(v_stream: dict) -> int:
    tags = v_stream.get("tags") or {}
    if "rotate" in tags:
        try:
            return int(float(tags["rotate"])) % 360
        except Exception:
            pass
    for sd in v_stream.get("side_data_list") or []:
        if "rotation" in sd:
            try:
                return int(float(sd["rotation"])) % 360
            except Exception:
                pass
    return 0


def probe_video_streams(mp4_path: Path, audit_data: dict | None, cert_data: dict | None) -> dict:
    """Đọc metadata video thực từ `ffprobe`, có fallback an toàn sang `.qc_audit.json` / `.qc_pass.json`."""
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin:
        try:
            proc = subprocess.run(
                [
                    ffprobe_bin,
                    "-v", "error",
                    "-show_streams",
                    "-show_format",
                    "-of", "json",
                    str(mp4_path),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                data = json.loads(proc.stdout)
                streams = data.get("streams") or []
                v_st = next((s for s in streams if s.get("codec_type") == "video"), None)
                a_st = next((s for s in streams if s.get("codec_type") == "audio"), None)
                if v_st:
                    w = int(v_st.get("width") or 0)
                    h = int(v_st.get("height") or 0)
                    rot = _extract_rotation(v_st)
                    if rot in (90, 270):
                        w, h = h, w
                    fmt = data.get("format") or {}
                    dur = float(fmt.get("duration") or v_st.get("duration") or 0.0)
                    fps = _parse_fps(v_st.get("avg_frame_rate")) or _parse_fps(v_st.get("r_frame_rate"))
                    bitrate_bps = float(fmt.get("bit_rate") or 0.0)
                    orientation = (
                        "horizontal" if w > h > 0 else ("vertical" if h > w > 0 else ("square" if w == h > 0 else "unknown"))
                    )
                    return {
                        "probe_source": "ffprobe",
                        "width": w,
                        "height": h,
                        "rotation": rot,
                        "orientation": orientation,
                        "aspect_ratio": round(w / h, 4) if h > 0 else None,
                        "fps": fps,
                        "duration_sec": round(dur, 3),
                        "v_codec": (v_st.get("codec_name") or "").lower(),
                        "v_profile": v_st.get("profile") or "",
                        "v_level": int(v_st.get("level") or 0),
                        "color_space": (v_st.get("color_space") or "").lower(),
                        "a_codec": (a_st.get("codec_name") or "").lower() if a_st else "none",
                        "a_sample_rate": int(a_st.get("sample_rate") or 0) if a_st else 0,
                        "bitrate_kbps": round(bitrate_bps / 1000.0, 1) if bitrate_bps > 0 else None,
                    }
        except Exception:
            pass

    # Fallback 1: đọc từ `<mp4>.qc_audit.json`
    if isinstance(audit_data, dict) and isinstance(audit_data.get("streams"), dict):
        st = audit_data["streams"]
        w = int(st.get("width") or 0)
        h = int(st.get("height") or 0)
        if w > 0 and h > 0:
            orientation = "horizontal" if w > h else ("vertical" if h > w else "square")
            return {
                "probe_source": "qc_audit_json",
                "width": w,
                "height": h,
                "rotation": 0,
                "orientation": orientation,
                "aspect_ratio": round(w / h, 4),
                "fps": st.get("fps"),
                "duration_sec": st.get("format_dur") or st.get("video_dur"),
                "v_codec": str(st.get("v_codec") or "").lower(),
                "v_profile": "",
                "v_level": 0,
                "color_space": "",
                "a_codec": str(st.get("a_codec") or "").lower(),
                "a_sample_rate": 0,
                "bitrate_kbps": None,
            }

    # Fallback 2: đọc metadata tùy chọn từ `.qc_pass.json`
    if isinstance(cert_data, dict):
        w = int(cert_data.get("width") or 0)
        h = int(cert_data.get("height") or 0)
        if w > 0 and h > 0:
            orientation = "horizontal" if w > h else ("vertical" if h > w else "square")
            return {
                "probe_source": "qc_pass_json",
                "width": w,
                "height": h,
                "rotation": 0,
                "orientation": orientation,
                "aspect_ratio": round(w / h, 4),
                "fps": cert_data.get("fps"),
                "duration_sec": cert_data.get("duration_sec"),
                "v_codec": str(cert_data.get("v_codec") or "").lower(),
                "v_profile": "",
                "v_level": 0,
                "color_space": "",
                "a_codec": str(cert_data.get("a_codec") or "").lower(),
                "a_sample_rate": 0,
                "bitrate_kbps": None,
            }

    return {
        "probe_source": "unavailable",
        "width": 0,
        "height": 0,
        "rotation": 0,
        "orientation": "unknown",
        "aspect_ratio": None,
        "fps": None,
        "duration_sec": None,
        "v_codec": "",
        "v_profile": "",
        "v_level": 0,
        "color_space": "",
        "a_codec": "",
        "a_sample_rate": 0,
        "bitrate_kbps": None,
    }


# =============================================================================
# 4. KIỂM ĐỊNH ĐẶT TÊN, QC_PASS, PHÂN LUỒNG `Ngang\` & LUFS
# =============================================================================

@dataclass
class Issue:
    code: str
    severity: str  # "ERROR" | "WARNING"
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "severity": self.severity, "message": self.message}


def _suggest_filename(raw_name: str, expected_brand: str | None) -> str:
    stem = Path(raw_name).stem
    brand = expected_brand or "HTPM"
    m_date = re.match(r"^(\d{6})[\s_-]+(.*)$", stem)
    if m_date:
        yymmdd = m_date.group(1)
        rest = m_date.group(2)
    else:
        yymmdd = datetime.date.today().strftime("%y%m%d")
        rest = stem
    rest = re.sub(r"[_-]+", " ", rest).strip()
    rest = re.sub(r"\s+final$", "", rest, flags=re.IGNORECASE).strip()
    if rest.lower().startswith(brand.lower() + " "):
        rest = rest[len(brand):].strip()
    if rest and rest.isupper():
        rest = rest.lower()
    rest = re.sub(r"\s+", " ", rest) or "tên nội dung tiếng Việt có dấu"
    return f"{yymmdd} {brand} {rest} final.mp4"


def validate_filename(filename: str, expected_brand: str | None) -> tuple[dict, list[Issue]]:
    """
    Kiểm tra chuẩn tên tệp: `<YYMMDD> <Brand> <tên tiếng Việt có dấu> final.mp4`.
    Cấm triệt để dấu gạch dưới `_FINAL.mp4`, thiếu ngày, sai thương hiệu, không dấu hoặc IN HOA toàn bộ.
    """
    issues: list[Issue] = []
    name = nfc(filename)
    parsed: dict[str, object] = {
        "filename": name,
        "yymmdd": None,
        "brand": None,
        "title": None,
        "valid": False,
        "suggested_filename": None,
    }

    if not name.endswith(".mp4"):
        if name.lower().endswith(".mp4"):
            issues.append(Issue(
                "FILENAME_UPPERCASE_EXT",
                "ERROR",
                f"Đuôi tệp phải là chữ thường '.mp4' (hiện tại: '{Path(name).suffix}').",
            ))
        else:
            issues.append(Issue(
                "FILENAME_NOT_MP4",
                "ERROR",
                f"Tệp '{name}' không có phần mở rộng '.mp4'.",
            ))

    if "_" in name or re.search(r"_final\.mp4$", name, re.IGNORECASE):
        issues.append(Issue(
            "FILENAME_UNDERSCORE_FORBIDDEN",
            "ERROR",
            "Cấm dùng dấu gạch dưới '_' hoặc hậu tố '_FINAL.mp4'; phải dùng khoảng trắng và ' final.mp4' chữ thường.",
        ))

    if "  " in name:
        issues.append(Issue(
            "FILENAME_DOUBLE_SPACES",
            "ERROR",
            "Tên tệp chứa nhiều khoảng trắng liên tiếp.",
        ))

    # Kiểm tra tiền tố ngày YYMMDD + khoảng trắng
    m_date = re.match(r"^(\d{6}) (.+)$", name)
    if not m_date:
        issues.append(Issue(
            "FILENAME_INVALID_DATE_PREFIX",
            "ERROR",
            "Thiếu tiền tố ngày 6 chữ số '<YYMMDD> ' ở đầu tên tệp (ví dụ: '261128 HTPM ... final.mp4').",
        ))
        parsed["suggested_filename"] = _suggest_filename(name, expected_brand)
        return parsed, issues

    yymmdd = m_date.group(1)
    after_date = m_date.group(2)
    try:
        datetime.datetime.strptime("20" + yymmdd, "%Y%m%d")
        parsed["yymmdd"] = yymmdd
    except ValueError:
        issues.append(Issue(
            "FILENAME_INVALID_CALENDAR_DATE",
            "ERROR",
            f"Tiền tố ngày '{yymmdd}' không phải ngày lịch hợp lệ (YYMMDD).",
        ))

    # Kiểm tra hậu tố ' final.mp4' chính xác
    if not after_date.endswith(" final.mp4"):
        issues.append(Issue(
            "FILENAME_INVALID_FINAL_SUFFIX",
            "ERROR",
            "Tên tệp phải kết thúc đúng bằng ' final.mp4' (chữ thường, có 1 khoảng trắng trước 'final.mp4').",
        ))
        body = re.sub(r"[\s_]+final\.mp4$", "", after_date, flags=re.IGNORECASE)
        body = re.sub(r"\.mp4$", "", body, flags=re.IGNORECASE).strip()
    else:
        body = after_date[: -len(" final.mp4")]

    # Kiểm tra thương hiệu
    detected_brand: str | None = None
    title: str = ""

    if expected_brand:
        exp_nfc = nfc(expected_brand)
        if body.startswith(exp_nfc + " "):
            detected_brand = exp_nfc
            title = body[len(exp_nfc) + 1:].strip()
        elif body.lower().startswith(exp_nfc.lower() + " "):
            actual_tok = body[: len(exp_nfc)]
            detected_brand = actual_tok
            title = body[len(exp_nfc) + 1:].strip()
            issues.append(Issue(
                "FILENAME_BRAND_CASING_MISMATCH",
                "ERROR",
                f"Viết hoa/thường mã thương hiệu chưa chuẩn: '{actual_tok}' (chuẩn bắt buộc: '{exp_nfc}').",
            ))
        else:
            issues.append(Issue(
                "FILENAME_BRAND_MISMATCH",
                "ERROR",
                f"Tên tệp không bắt đầu bằng mã thương hiệu chuẩn '{exp_nfc}' sau ngày '{yymmdd}'.",
            ))
            title = body
    else:
        matched_known = None
        for known in KNOWN_BRAND_PREFIXES:
            if body.startswith(known + " "):
                matched_known = known
                title = body[len(known) + 1:].strip()
                break
        if matched_known:
            detected_brand = matched_known
        else:
            parts = body.split(" ", 1)
            if len(parts) == 2 and parts[0]:
                detected_brand = parts[0]
                title = parts[1].strip()
            else:
                issues.append(Issue(
                    "FILENAME_MISSING_BRAND_OR_TITLE",
                    "ERROR",
                    "Không tách được cặp '<Thương hiệu> <tên nội dung>' sau tiền tố ngày YYMMDD.",
                ))
                title = body

    parsed["brand"] = detected_brand
    parsed["title"] = title

    if len(title) < 3:
        issues.append(Issue(
            "FILENAME_EMPTY_TITLE",
            "ERROR",
            "Phần tên nội dung tiếng Việt quá ngắn hoặc bị trống.",
        ))
    else:
        alpha_chars = [c for c in title if c.isalpha()]
        if len(alpha_chars) >= 6 and all(c.isupper() for c in alpha_chars):
            issues.append(Issue(
                "FILENAME_ALL_CAPS_TITLE",
                "ERROR",
                f"Phần tên nội dung '{title}' đang viết IN HOA TOÀN BỘ; phải dùng tiếng Việt có dấu tự nhiên.",
            ))
        if not has_vietnamese_diacritics(title):
            issues.append(Issue(
                "FILENAME_NO_VIETNAMESE_DIACRITICS",
                "ERROR",
                f"Phần tên nội dung '{title}' không có dấu tiếng Việt; bắt buộc đặt tên tiếng Việt có dấu.",
            ))

    has_error = any(i.severity == "ERROR" for i in issues)
    parsed["valid"] = not has_error
    if has_error:
        parsed["suggested_filename"] = _suggest_filename(name, expected_brand or detected_brand)
    return parsed, issues


def validate_qc_certificate(mp4_path: Path, strict_fingerprint: bool = True) -> tuple[dict, dict | None, dict | None, list[Issue]]:
    """Kiểm tra `<mp4>.qc_pass.json` trạng thái PASS + khóa dấu vân tay SHA-256 (khớp `video_qc_gate.py`)."""
    issues: list[Issue] = []
    canonical_cert = Path(str(mp4_path) + ".qc_pass.json")
    alt_cert = mp4_path.with_suffix(".qc_pass.json")
    audit_path = Path(str(mp4_path) + ".qc_audit.json")

    audit_data: dict | None = None
    if audit_path.is_file():
        try:
            audit_data = json.loads(audit_path.read_text(encoding="utf-8"))
        except Exception:
            audit_data = None

    cert_summary: dict[str, object] = {
        "cert_path": str(canonical_cert),
        "exists": False,
        "verdict": None,
        "auditor": None,
        "auditor_verified": False,
        "fingerprint_matched": False,
        "integrated_lufs": None,
        "true_peak_dbtp": None,
        "valid": False,
    }

    if not canonical_cert.is_file():
        if alt_cert.is_file():
            issues.append(Issue(
                "QC_CERT_NON_CANONICAL_NAME",
                "ERROR",
                f"Tìm thấy '{alt_cert.name}' nhưng quy chuẩn bắt buộc là '{canonical_cert.name}'.",
            ))
        else:
            issues.append(Issue(
                "MISSING_QC_PASS_CERT",
                "ERROR",
                f"Thiếu tệp chứng nhận kiểm duyệt bắt buộc '{canonical_cert.name}'. Hãy chạy video_qc_gate.py inspect & sign.",
            ))
        return cert_summary, None, audit_data, issues

    cert_summary["exists"] = True
    try:
        cert_data = json.loads(canonical_cert.read_text(encoding="utf-8"))
        if not isinstance(cert_data, dict):
            raise ValueError("JSON root must be object")
    except Exception as exc:
        issues.append(Issue(
            "INVALID_QC_PASS_JSON",
            "ERROR",
            f"Không đọc được JSON chứng nhận '{canonical_cert.name}': {exc}",
        ))
        return cert_summary, None, audit_data, issues

    verdict = str(cert_data.get("verdict") or "").upper().strip()
    auditor_verified = cert_data.get("auditor_verified")
    auditor = str(cert_data.get("auditor") or "").strip()
    notes = str(cert_data.get("notes") or "").strip()

    cert_summary["verdict"] = verdict or None
    cert_summary["auditor"] = auditor or None
    cert_summary["auditor_verified"] = bool(auditor_verified) if auditor_verified is not None else (verdict == "PASS")

    if verdict != "PASS":
        issues.append(Issue(
            "QC_VERDICT_NOT_PASS",
            "ERROR",
            f"Chứng nhận QC không ở trạng thái PASS (verdict='{verdict or 'MISSING'}').",
        ))

    if auditor_verified is False:
        issues.append(Issue(
            "QC_AUDITOR_NOT_VERIFIED",
            "ERROR",
            "Trường 'auditor_verified' trong .qc_pass.json đang là false.",
        ))

    if not auditor:
        issues.append(Issue(
            "QC_MISSING_AUDITOR",
            "WARNING",
            "Chứng nhận QC chưa ghi tên kiểm duyệt viên ('auditor').",
        ))

    if len(notes) < 30:
        issues.append(Issue(
            "QC_NOTES_TOO_SHORT",
            "WARNING",
            "Ghi chú kiểm duyệt ('notes') ngắn hơn 30 ký tự so với chuẩn video_qc_gate.py.",
        ))

    # Kiểm tra dấu vân tay chống tráo/render đè MP4
    actual_fp = file_fingerprint(mp4_path)
    fp_ok = True
    has_fp_fields = ("file_size" in cert_data) or ("sha256_head_tail" in cert_data)
    if has_fp_fields:
        if "file_size" in cert_data and int(cert_data["file_size"]) != actual_fp["file_size"]:
            fp_ok = False
            issues.append(Issue(
                "QC_FINGERPRINT_SIZE_MISMATCH",
                "ERROR",
                f"Kích thước MP4 ({actual_fp['file_size']} B) khác chứng nhận ({cert_data['file_size']} B) — cần chạy lại QC.",
            ))
        if (
            "sha256_head_tail" in cert_data
            and str(cert_data["sha256_head_tail"]).lower() != str(actual_fp["sha256_head_tail"]).lower()
        ):
            fp_ok = False
            issues.append(Issue(
                "QC_FINGERPRINT_HASH_MISMATCH",
                "ERROR",
                "Dấu vân tay SHA-256 (64KB đầu/cuối) của MP4 không khớp .qc_pass.json — tệp đã thay đổi sau khi ký PASS.",
            ))
    else:
        fp_ok = False
        sev = "ERROR" if strict_fingerprint else "WARNING"
        issues.append(Issue(
            "QC_FINGERPRINT_MISSING",
            sev,
            "Chứng nhận .qc_pass.json thiếu trường khóa vân tay 'file_size' / 'sha256_head_tail'.",
        ))
    cert_summary["fingerprint_matched"] = fp_ok

    # Lấy thông số LUFS và True Peak từ .qc_pass.json (hoặc fallback sang .qc_audit.json)
    lufs = cert_data.get("integrated_lufs")
    if lufs is None and isinstance(audit_data, dict):
        lufs = audit_data.get("integrated_lufs")
    true_peak = cert_data.get("true_peak_dbtp")
    if true_peak is None and isinstance(audit_data, dict):
        true_peak = audit_data.get("true_peak_dbtp")

    cert_summary["integrated_lufs"] = float(lufs) if isinstance(lufs, (int, float)) else None
    cert_summary["true_peak_dbtp"] = float(true_peak) if isinstance(true_peak, (int, float)) else None
    cert_summary["valid"] = not any(i.severity == "ERROR" for i in issues)
    return cert_summary, cert_data, audit_data, issues


def resolve_loudness_profile(mode: str, orientation: str, brand: str | None, title: str | None) -> dict:
    """Xác định ngưỡng mục tiêu LUFS: -14.0 LUFS (hữu cơ / 16:9 / TV) hoặc -11.0 LUFS (Reels Ads chuyển đổi)."""
    if orientation == "horizontal":
        return {
            "profile": "organic_16x9_tv",
            "target_lufs": -14.0,
            "min_lufs": -15.5,
            "max_lufs": -12.5,
            "max_true_peak_dbtp": -1.0,
            "reason": "Bản ngang 16:9 (YouTube & Màn hình TV Showroom) khóa chuẩn phát sóng -14.0 LUFS.",
        }

    selected_mode = mode
    reason = "Thiết lập tường minh qua --mode."
    if mode == "auto":
        title_l = nfc(title or "").lower()
        is_ads_brand = (brand in ADS_DEFAULT_BRANDS)
        matched_kw = next((kw for kw in ADS_TITLE_KEYWORDS if kw in title_l), None)
        if is_ads_brand or matched_kw:
            selected_mode = "ads"
            reason = (
                f"Tự động nhận diện Reels Ads chuyển đổi (thương hiệu='{brand}', từ khóa='{matched_kw or 'y tế chuyển đổi'}')."
            )
        else:
            selected_mode = "organic"
            reason = "Tự động áp chuẩn nội dung hữu cơ (-14.0 LUFS)."

    if selected_mode == "ads":
        return {
            "profile": "ads_conversion",
            "target_lufs": -11.0,
            "min_lufs": -12.2,
            "max_lufs": -9.8,
            "max_true_peak_dbtp": -0.8,
            "reason": reason,
        }

    return {
        "profile": "organic_short",
        "target_lufs": -14.0,
        "min_lufs": -15.5,
        "max_lufs": -12.5,
        "max_true_peak_dbtp": -1.0,
        "reason": reason,
    }


def evaluate_routing_and_matrix(
    mp4_path: Path,
    scan_root: Path,
    streams: dict,
    cert_summary: dict,
    brand: str | None,
    title: str | None,
    mode: str,
) -> tuple[dict, dict, list[Issue]]:
    """Kiểm tra phân luồng thư mục `Ngang\\`, ngưỡng LUFS và ma trận sẵn sàng 5 nền tảng."""
    issues: list[Issue] = []
    rel_parts = mp4_path.relative_to(scan_root).parts[:-1]
    lower_parts = [p.lower() for p in rel_parts]
    in_ngang = ("ngang" in lower_parts) or (scan_root.name.lower() == "ngang")
    exact_ngang = ("Ngang" in rel_parts) or (scan_root.name == "Ngang")

    if in_ngang and not exact_ngang:
        issues.append(Issue(
            "NGANG_FOLDER_CASING",
            "WARNING",
            "Thư mục chứa bản ngang nên viết đúng chính tả hoa-thường là 'Ngang'.",
        ))

    orientation = streams.get("orientation", "unknown")
    width = int(streams.get("width") or 0)
    height = int(streams.get("height") or 0)
    fps = streams.get("fps")
    dur = streams.get("duration_sec")
    v_codec = streams.get("v_codec", "")
    v_level = int(streams.get("v_level") or 0)

    if streams.get("probe_source") == "unavailable":
        issues.append(Issue(
            "MEDIA_PROBE_UNAVAILABLE",
            "WARNING",
            "Không đọc được thông số stream video qua ffprobe hoặc .qc_audit.json; chỉ kiểm tra định tuyến theo vị trí thư mục.",
        ))
        orientation = "horizontal" if in_ngang else "vertical"

    if orientation == "horizontal":
        if not in_ngang:
            issues.append(Issue(
                "HORIZONTAL_OUTSIDE_NGANG_DIR",
                "ERROR",
                f"Video ngang {width}x{height} (16:9) bắt buộc phải lưu trong thư mục con 'Ngang\\', không để ngoài gốc.",
            ))
    elif orientation == "vertical":
        if in_ngang:
            issues.append(Issue(
                "VERTICAL_INSIDE_NGANG_DIR",
                "ERROR",
                f"Video dọc {width}x{height} (9:16) bị đặt nhầm vào thư mục 'Ngang\\'; phải chuyển ra ngoài thư mục gốc ngày/kênh.",
            ))
    elif orientation == "square":
        issues.append(Issue(
            "UNSUPPORTED_SQUARE_ASPECT",
            "ERROR",
            f"Video tỷ lệ vuông {width}x{height} không thuộc chuẩn 9:16 hoặc 16:9 của ma trận xuất bản.",
        ))

    # Kiểm tra quy tắc thư mục phẳng của HTPM
    if brand == "HTPM" and rel_parts:
        extra_folders = [
            p for p in rel_parts
            if p.lower() != "ngang" and not DATE_FOLDER_RE.match(nfc(p))
        ]
        if extra_folders:
            issues.append(Issue(
                "HTPM_EXTRA_SUBFOLDER_WARNING",
                "WARNING",
                f"HTPM áp dụng thư mục phẳng theo ngày (chỉ cho phép thư mục ngày và 'Ngang\\'); phát hiện thư mục con ngoài chuẩn: {extra_folders}.",
            ))

    # Kiểm tra LUFS & True Peak
    loudness_cfg = resolve_loudness_profile(mode, orientation, brand, title)
    measured_lufs = cert_summary.get("integrated_lufs")
    measured_tp = cert_summary.get("true_peak_dbtp")

    if measured_lufs is None:
        issues.append(Issue(
            "LUFS_NOT_RECORDED_IN_QC",
            "WARNING",
            f"Chưa ghi nhận 'integrated_lufs' trong .qc_pass.json (mục tiêu: {loudness_cfg['target_lufs']:.1f} LUFS).",
        ))
    elif measured_lufs <= -50.0:
        issues.append(Issue(
            "AUDIO_SILENT_OR_MISSING",
            "ERROR",
            f"Âm lượng đo được quá nhỏ/im lặng ({measured_lufs:.2f} LUFS).",
        ))
    elif not (loudness_cfg["min_lufs"] <= measured_lufs <= loudness_cfg["max_lufs"]):
        issues.append(Issue(
            "LOUDNESS_OUT_OF_RANGE",
            "ERROR",
            (
                f"Âm lượng {measured_lufs:.2f} LUFS lệch ngưỡng mục tiêu {loudness_cfg['target_lufs']:.1f} LUFS "
                f"(cho phép {loudness_cfg['min_lufs']:.1f} .. {loudness_cfg['max_lufs']:.1f} LUFS cho {loudness_cfg['profile']})."
            ),
        ))

    if measured_tp is not None and measured_tp > loudness_cfg["max_true_peak_dbtp"]:
        issues.append(Issue(
            "TRUE_PEAK_EXCEEDED",
            "ERROR",
            f"True Peak {measured_tp:.2f} dBTP vượt trần cho phép ({loudness_cfg['max_true_peak_dbtp']:.1f} dBTP).",
        ))

    # Đánh giá chi tiết từng nền tảng trong ma trận 5 kênh
    platform_readiness: dict[str, dict] = {}
    aspect = (width / height) if (width > 0 and height > 0) else None

    for key, spec in PLATFORM_MATRIX.items():
        if spec["orientation"] != orientation:
            platform_readiness[key] = {
                "display_name": spec["display_name"],
                "status": "NOT_APPLICABLE",
                "notes": [f"Kênh yêu cầu hướng {spec['aspect_ratio']}, tệp hiện tại là {orientation}."],
            }
            continue

        notes: list[str] = []
        blockers: list[str] = []

        if spec["require_ngang_folder"] and not in_ngang:
            blockers.append("Bắt buộc đặt trong thư mục 'Ngang\\'.")
        if not spec["require_ngang_folder"] and in_ngang:
            blockers.append("Không được đặt trong thư mục 'Ngang\\'.")

        if aspect is not None and abs(aspect - spec["target_ratio"]) > 0.04:
            blockers.append(
                f"Tỷ lệ khung hình thực ({width}x{height}, ratio={aspect:.3f}) lệch chuẩn {spec['aspect_ratio']}."
            )

        if width > 0 and height > 0:
            if orientation == "vertical" and (width < 1080 or height < 1920):
                notes.append(f"Độ phân giải {width}x{height} thấp hơn chuẩn Full HD dọc 1080x1920.")
            elif orientation == "horizontal" and (width < 1920 or height < 1080):
                notes.append(f"Độ phân giải {width}x{height} thấp hơn chuẩn Full HD ngang 1920x1080.")

        if dur is not None and dur > spec["max_duration_sec"]:
            notes.append(
                f"Thời lượng {dur:.1f}s vượt giới hạn tối ưu/trần {spec['max_duration_sec']:.0f}s của {spec['display_name']}."
            )
        elif key == "youtube_shorts" and dur is not None and dur > 60.0:
            notes.append(f"Thời lượng {dur:.1f}s > 60s (Shorts vẫn hỗ trợ tới 180s nhưng vùng giữ chân tốt nhất <= 60s).")

        if key == "youtube_shorts" and loudness_cfg["profile"] == "ads_conversion":
            notes.append("Bản Reels Ads -11.0 LUFS sẽ được YouTube tự cân bằng nhẹ xuống -14 LUFS khi phát Shorts.")

        if key == "tv_showroom":
            if v_codec and v_codec != "h264":
                notes.append(f"Codec '{v_codec}' có thể kén Smart TV đời cũ; khuyến nghị H.264 High Level <= 4.2.")
            if v_level > spec["max_h264_level"]:
                notes.append(f"H.264 Level {v_level / 10:.1f} > 4.2; kiểm tra tương thích phát USB trên TV showroom.")
            if fps is not None and fps > 30.5:
                notes.append(f"TV showroom ưu tiên 30fps hằng định (hiện tại {fps}fps).")
            notes.append("Đảm bảo phụ đề TV >= 43px đọc rõ từ 3–5m và 0% viền đen letterbox.")

        if spec["safe_zone_required"]:
            notes.append("Áp dụng 5 Vùng Đen Cấm 9:16 (Y in [250..1545], nửa dưới Y>=860 giữ X in [54..884]).")

        platform_readiness[key] = {
            "display_name": spec["display_name"],
            "status": "BLOCKED" if blockers else "READY",
            "target_lufs": spec["lufs_ads"] if loudness_cfg["profile"] == "ads_conversion" else spec["lufs_organic"],
            "blockers": blockers,
            "notes": notes,
        }

    routing_info = {
        "relative_dir": str(Path(*rel_parts)) if rel_parts else ".",
        "in_ngang_folder": in_ngang,
        "exact_ngang_casing": exact_ngang,
        "detected_orientation": orientation,
        "loudness_profile": loudness_cfg,
    }
    return routing_info, platform_readiness, issues


# =============================================================================
# 5. BỘ SINH CAPTION + HASHTAGS + TAGS CHUẨN SEO ĐA NỀN TẢNG
# =============================================================================

def _extract_topic_keywords(title: str) -> list[str]:
    clean = nfc(title).strip()
    tokens = re.findall(r"[0-9A-Za-zÀ-ỹ]+", clean)
    keywords: list[str] = []
    # Tạo cụm 2 từ tự nhiên trước (giàu nghĩa SEO tiếng Việt hơn từ đơn)
    for i in range(len(tokens) - 1):
        a, b = tokens[i], tokens[i + 1]
        aa, bb = strip_diacritics(a).lower(), strip_diacritics(b).lower()
        if aa not in STOP_WORDS and bb not in STOP_WORDS and len(aa) >= 2 and len(bb) >= 2:
            phrase = f"{a} {b}"
            if phrase.lower() not in [k.lower() for k in keywords]:
                keywords.append(phrase)
    # Bổ sung từ đơn nổi bật
    for tok in tokens:
        t_ascii = strip_diacritics(tok).lower()
        if t_ascii not in STOP_WORDS and len(t_ascii) >= 3:
            if tok.lower() not in [k.lower() for k in keywords]:
                keywords.append(tok)
    return keywords[:8]


def _to_hashtag(phrase: str) -> str:
    ascii_str = strip_diacritics(phrase)
    parts = re.findall(r"[0-9A-Za-z]+", ascii_str)
    if not parts:
        return ""
    camel = "".join(p.capitalize() for p in parts)
    return "#" + camel


def _truncate_clean(text: str, max_len: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1].rsplit(" ", 1)[0].rstrip(" ,.;:-–—")
    return f"{cut}…"


def _dedupe_hashtags(tags: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for tag in tags:
        t = tag.strip()
        if not t or not t.startswith("#") or len(t) < 3:
            continue
        k = t.lower()
        if k not in seen:
            seen.add(k)
            result.append(t)
        if len(result) >= limit:
            break
    return result


def generate_seo_captions(
    brand: str | None,
    title: str | None,
    yymmdd: str | None,
    orientation: str,
    loudness_profile: str,
) -> dict:
    """Tự động sinh bộ Caption + Hashtags + Tags chuẩn SEO theo nền tảng & thương hiệu."""
    brand_key = normalize_brand(brand) or (brand or "Thương Hiệu")
    profile = BRAND_SEO_PROFILES.get(
        brand_key,
        {
            "full_name": brand_key,
            "niche": "giải pháp và trải nghiệm chất lượng cao",
            "core_hashtags": [_to_hashtag(brand_key) or "#ThuongHieu", "#VideoChuyenNghiep", "#KienThucHuuIch"],
            "cta_short": "Lưu lại video và bình luận nếu bạn muốn xem thêm nội dung tương tự.",
            "cta_reels": f"Nhắn tin trực tiếp cho {brand_key} để được tư vấn nhanh chóng và chi tiết.",
            "cta_youtube": f"Đăng ký kênh {brand_key} để cập nhật thêm nhiều video hữu ích mới nhất.",
            "contact": brand_key,
        },
    )

    clean_title = nfc(title or "Nội dung nổi bật").strip()
    title_cap = clean_title[:1].upper() + clean_title[1:] if clean_title else "Nội dung nổi bật"
    topic_kws = _extract_topic_keywords(clean_title)
    topic_hashtags = [_to_hashtag(kw) for kw in topic_kws if len(kw) >= 4]
    is_ads = (loudness_profile == "ads_conversion")

    base_tags = list(
        dict.fromkeys(
            [profile["full_name"], brand_key, clean_title, strip_diacritics(clean_title)]
            + topic_kws
            + [strip_diacritics(k) for k in topic_kws]
        )
    )[:12]

    # Luôn sinh đủ 3 nền tảng short-form (TikTok, FB Reels, YT Shorts) cho video dọc
    # và sinh YouTube 16:9 + TV Showroom cho video ngang trong Ngang\
    if orientation == "horizontal":
        yt_title = _truncate_clean(f"{title_cap} | {profile['full_name']}", 70)
        yt_hashtags = _dedupe_hashtags(
            profile["core_hashtags"] + topic_hashtags + ["#VideoChinhThuc"],
            limit=7,
        )
        yt_description = (
            f"{title_cap} — {profile['full_name']} mang đến góc nhìn trọn vẹn về {profile['niche']}.\n\n"
            f"Điểm nổi bật trong video:\n"
            f"00:00 Mở đầu & đặt vấn đề\n"
            f"00:15 Nội dung trọng tâm: {title_cap}\n"
            f"01:00 Tổng kết & hướng dẫn liên hệ\n\n"
            f"{profile['cta_youtube']}\n"
            f"Thông tin liên hệ: {profile['contact']}\n\n"
            f"{' '.join(yt_hashtags)}"
        )
        tv_label = f"{yymmdd or 'YYMMDD'} | {brand_key} | {title_cap}"
        return {
            "target_scope": "horizontal_16x9",
            "youtube_16x9": {
                "title": yt_title,
                "title_char_count": len(yt_title),
                "description": yt_description,
                "hashtags": yt_hashtags,
                "seo_tags": base_tags,
            },
            "tv_showroom": {
                "playlist_label": tv_label,
                "playback_mode": "Loop liền mạch (Repeat All) · Âm lượng chuẩn -14.0 LUFS",
                "display_notes": "Chế độ hình ảnh Standard/Cinema (SDR bt709), tắt Overscan/Zoom TV để giữ nguyên khung hình 1920x1080.",
            },
        }

    # --- TikTok (9:16) ---
    tiktok_hook = _truncate_clean(
        f"{title_cap} — điều nhiều người thường bỏ qua!" if not is_ads else f"{title_cap} — ưu đãi đáng chú ý hôm nay!",
        80,
    )
    tiktok_hashtags = _dedupe_hashtags(
        profile["core_hashtags"][:2] + topic_hashtags[:2] + ["#LearnOnTikTok", "#XuHuong"],
        limit=5,
    )
    tiktok_body = (
        f"{tiktok_hook}\n"
        f"Cùng {profile['full_name']} tìm hiểu nhanh về {clean_title} trong video này.\n"
        f"{profile['cta_short']}"
    )
    tiktok_full = f"{tiktok_body}\n\n{' '.join(tiktok_hashtags)}"

    # --- Facebook Reels (9:16) ---
    fb_hook = (
        f"{title_cap.upper()} — Đừng bỏ lỡ thông tin quan trọng này!"
        if is_ads
        else f"{title_cap} — Giải đáp nhanh gọn từ {profile['full_name']}"
    )
    fb_hashtags = _dedupe_hashtags(
        profile["core_hashtags"][:3] + topic_hashtags[:2] + ["#FacebookReels"],
        limit=6,
    )
    fb_body = (
        f"{fb_hook}\n\n"
        f"- Chủ đề trọng tâm: {title_cap}\n"
        f"- Chuyên mục: {profile['niche'].capitalize()}\n\n"
        f"{profile['cta_reels']}\n"
        f"{profile['contact']}"
    )
    fb_full = f"{fb_body}\n\n{' '.join(fb_hashtags)}"

    # --- YouTube Shorts (9:16) ---
    shorts_suffix = " #Shorts"
    shorts_title_core = _truncate_clean(f"{title_cap} | {profile['full_name']}", 100 - len(shorts_suffix))
    shorts_title = f"{shorts_title_core}{shorts_suffix}"
    shorts_hashtags = _dedupe_hashtags(
        ["#Shorts"] + profile["core_hashtags"][:2] + topic_hashtags[:2],
        limit=5,
    )
    shorts_desc = (
        f"{title_cap} cùng {profile['full_name']} ({profile['niche']}).\n"
        f"{profile['cta_youtube']}\n"
        f"Liên hệ: {profile['contact']}\n\n"
        f"{' '.join(shorts_hashtags)}"
    )

    return {
        "target_scope": "vertical_9x16",
        "tiktok": {
            "hook_line": tiktok_hook,
            "caption": tiktok_body,
            "hashtags": tiktok_hashtags,
            "full_post_text": tiktok_full,
            "char_count": len(tiktok_full),
        },
        "facebook_reels": {
            "hook_line": fb_hook,
            "caption": fb_body,
            "hashtags": fb_hashtags,
            "full_post_text": fb_full,
            "char_count": len(fb_full),
        },
        "youtube_shorts": {
            "title": shorts_title,
            "title_char_count": len(shorts_title),
            "description": shorts_desc,
            "hashtags": shorts_hashtags,
            "seo_tags": base_tags,
        },
    }


# =============================================================================
# 6. BỘ ĐIỀU PHỐI QUÉT THƯ MỤC & XUẤT BÁO CÁO
# =============================================================================

def discover_mp4_files(scan_root: Path) -> list[Path]:
    found: list[Path] = []
    for root, dirs, files in os.walk(scan_root):
        # Bỏ qua thư mục tạm kỹ thuật không chứa thành phẩm
        dirs[:] = sorted(
            d for d in dirs
            if not d.startswith(".") and d.lower() not in {"__pycache__", "_qc_gate_sheets", "node_modules"}
        )
        for fname in sorted(files):
            if fname.lower().endswith(".mp4"):
                found.append(Path(root) / fname)
    return found


def validate_directory(
    scan_dir: Path,
    brand: str | None = None,
    mode: str = "auto",
    generate_captions: bool = False,
    strict_fingerprint: bool = True,
) -> dict:
    scan_root = scan_dir.resolve()
    if not scan_root.is_dir():
        raise FileNotFoundError(f"Không tìm thấy thư mục thành phẩm: {scan_root}")

    expected_brand = normalize_brand(brand)
    mp4_files = discover_mp4_files(scan_root)

    records: list[dict] = []
    passed_count = 0
    failed_count = 0
    platform_ready_counts: dict[str, int] = {k: 0 for k in PLATFORM_MATRIX}

    for mp4_path in mp4_files:
        all_issues: list[Issue] = []

        # 1. Kiểm tra đặt tên chuẩn
        name_info, name_issues = validate_filename(mp4_path.name, expected_brand)
        all_issues.extend(name_issues)

        # 2. Kiểm tra chứng nhận .qc_pass.json & dấu vân tay
        cert_summary, cert_data, audit_data, qc_issues = validate_qc_certificate(
            mp4_path, strict_fingerprint=strict_fingerprint
        )
        all_issues.extend(qc_issues)

        # 3. Đọc stream thực tế (ffprobe / audit fallback)
        streams = probe_video_streams(mp4_path, audit_data, cert_data)

        # 4. Kiểm tra phân luồng Ngang\, ngưỡng LUFS và ma trận 5 kênh
        effective_brand = expected_brand or (str(name_info["brand"]) if name_info.get("brand") else None)
        effective_title = str(name_info["title"]) if name_info.get("title") else mp4_path.stem

        routing_info, platform_matrix, routing_issues = evaluate_routing_and_matrix(
            mp4_path=mp4_path,
            scan_root=scan_root,
            streams=streams,
            cert_summary=cert_summary,
            brand=effective_brand,
            title=effective_title,
            mode=mode,
        )
        all_issues.extend(routing_issues)

        errors = [i.to_dict() for i in all_issues if i.severity == "ERROR"]
        warnings = [i.to_dict() for i in all_issues if i.severity == "WARNING"]
        file_status = "PASS" if not errors else "FAIL"

        if file_status == "PASS":
            passed_count += 1
            for p_key, p_val in platform_matrix.items():
                if p_val.get("status") == "READY":
                    platform_ready_counts[p_key] += 1
        else:
            failed_count += 1
            for p_val in platform_matrix.values():
                if p_val.get("status") == "READY":
                    p_val["status"] = "BLOCKED"
                    p_val.setdefault("blockers", []).append("Tệp chưa đạt các tiêu chí kiểm định bắt buộc.")

        record: dict[str, object] = {
            "relative_path": str(mp4_path.relative_to(scan_root)),
            "absolute_path": str(mp4_path),
            "status": file_status,
            "naming": name_info,
            "qc_certificate": cert_summary,
            "media_streams": streams,
            "routing_and_loudness": routing_info,
            "platform_readiness": platform_matrix,
            "errors": errors,
            "warnings": warnings,
        }

        if generate_captions:
            record["seo_captions"] = generate_seo_captions(
                brand=effective_brand,
                title=effective_title,
                yymmdd=str(name_info["yymmdd"]) if name_info.get("yymmdd") else None,
                orientation=str(routing_info["detected_orientation"]),
                loudness_profile=str(routing_info["loudness_profile"]["profile"]),
            )

        records.append(record)

    overall_status = "PASS" if (len(mp4_files) > 0 and failed_count == 0) else "FAIL"
    report = {
        "schema_version": "v7.0-multi-platform-publish-matrix",
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "scan_dir": str(scan_root),
        "expected_brand": expected_brand,
        "mode": mode,
        "generate_captions": generate_captions,
        "safe_zone_9x16_spec": SAFE_ZONE_9X16,
        "summary": {
            "overall_status": overall_status,
            "total_mp4": len(mp4_files),
            "passed": passed_count,
            "failed": failed_count,
            "platform_ready_counts": platform_ready_counts,
        },
        "files": records,
    }
    return report


def render_captions_markdown(report: dict) -> str:
    lines = [
        "# Bộ Caption & Hashtags Chuẩn SEO Đa Nền Tảng",
        "",
        f"- **Thư mục quét:** `{report['scan_dir']}`",
        f"- **Thương hiệu:** `{report.get('expected_brand') or 'Tự nhận diện'}`",
        f"- **Thời điểm tạo:** `{report['generated_at']}`",
        "",
    ]
    for item in report.get("files", []):
        captions = item.get("seo_captions")
        if not captions:
            continue
        lines.append(f"## {item['relative_path']} (`{item['status']}`)")
        lines.append("")
        if captions.get("target_scope") == "vertical_9x16":
            tt = captions["tiktok"]
            fb = captions["facebook_reels"]
            yt = captions["youtube_shorts"]
            lines += [
                "### TikTok",
                "```text",
                tt["full_post_text"],
                "```",
                "",
                "### Facebook Reels",
                "```text",
                fb["full_post_text"],
                "```",
                "",
                "### YouTube Shorts",
                f"- **Tiêu đề:** {yt['title']}",
                f"- **Tags:** {', '.join(yt['seo_tags'])}",
                "```text",
                yt["description"],
                "```",
                "",
            ]
        else:
            yt16 = captions["youtube_16x9"]
            tv = captions["tv_showroom"]
            lines += [
                "### YouTube 16:9 (`Ngang\\`)",
                f"- **Tiêu đề:** {yt16['title']}",
                f"- **Tags:** {', '.join(yt16['seo_tags'])}",
                "```text",
                yt16["description"],
                "```",
                "",
                "### Màn hình TV Showroom (`Ngang\\`)",
                f"- **Nhãn playlist:** {tv['playlist_label']}",
                f"- **Chế độ phát:** {tv['playback_mode']}",
                f"- **Ghi chú hiển thị:** {tv['display_notes']}",
                "",
            ]
    return "\n".join(lines).rstrip() + "\n"


def print_console_summary(report: dict) -> None:
    s = report["summary"]
    print(f"=== MULTI-PLATFORM PUBLISH MATRIX V7 [{s['overall_status']}] ===")
    print(f"  Thư mục     : {report['scan_dir']}")
    print(f"  Thương hiệu : {report.get('expected_brand') or '(Tự nhận diện)'} | Mode: {report['mode']}")
    print(f"  Tổng MP4    : {s['total_mp4']} | PASS: {s['passed']} | FAIL: {s['failed']}")
    print(f"  Sẵn sàng    : {s['platform_ready_counts']}")
    for rec in report["files"]:
        mark = "PASS" if rec["status"] == "PASS" else "FAIL"
        orient = rec["routing_and_loudness"]["detected_orientation"]
        lufs = rec["qc_certificate"].get("integrated_lufs")
        lufs_s = f"{lufs:.1f} LUFS" if isinstance(lufs, (int, float)) else "N/A"
        print(f"  [{mark}] {rec['relative_path']} ({orient}, {lufs_s})")
        for err in rec["errors"]:
            print(f"         ERROR [{err['code']}]: {err['message']}")
        for warn in rec["warnings"]:
            print(f"         WARN  [{warn['code']}]: {warn['message']}")


# =============================================================================
# 7. BỘ TỰ KIỂM THỬ 10 KỊCH BẢN (`--self-test`)
# =============================================================================

def _create_test_mp4(path: Path, width: int, height: int, use_ffmpeg: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if use_ffmpeg:
        ffmpeg_bin = shutil.which("ffmpeg")
        if ffmpeg_bin:
            cmd = [
                ffmpeg_bin, "-y", "-v", "error",
                "-f", "lavfi", "-i", f"color=c=0x16222A:s={width}x{height}:d=0.2:r=30",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                "-t", "0.2",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                str(path),
            ]
            proc = subprocess.run(cmd, capture_output=True)
            if proc.returncode == 0 and path.is_file() and path.stat().st_size > 0:
                return
    # Fallback nhẹ khi môi trường không có ffmpeg
    path.write_bytes(f"DUMMY_MP4_{width}x{height}_{path.name}".encode("utf-8") * 64)


def _write_qc_files(
    mp4_path: Path,
    width: int,
    height: int,
    verdict: str = "PASS",
    auditor_verified: bool = True,
    lufs: float = -14.0,
    true_peak: float = -1.2,
    tamper_hash: bool = False,
) -> None:
    fp = file_fingerprint(mp4_path)
    if tamper_hash:
        fp["sha256_head_tail"] = "0" * 64
    audit = {
        "video_path": str(mp4_path),
        "fingerprint": fp,
        "streams": {
            "width": width,
            "height": height,
            "fps": 30.0,
            "format_dur": 45.0,
            "v_codec": "h264",
            "a_codec": "aac",
        },
        "integrated_lufs": lufs,
        "true_peak_dbtp": true_peak,
        "machine_status": "READY_FOR_VISUAL_SIGN_OFF",
    }
    Path(str(mp4_path) + ".qc_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    cert = {
        "signed_at": datetime.datetime.now().isoformat(),
        "certified_path": str(mp4_path),
        "verdict": verdict,
        "auditor_verified": auditor_verified,
        "auditor": "video-qc-auditor",
        "notes": "Đã kiểm tra 100% cú cắt, khóa đúng SKU sản phẩm, 0% từ lặp và chuẩn 5 vùng an toàn 9:16.",
        "cut_count": 14,
        "integrated_lufs": lufs,
        "true_peak_dbtp": true_peak,
        **fp,
    }
    Path(str(mp4_path) + ".qc_pass.json").write_text(
        json.dumps(cert, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def run_self_test() -> None:
    use_ffmpeg = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))

    with TemporaryDirectory(prefix="publish_matrix_selftest_") as tmp:
        root = Path(tmp)
        htpm_dir = root / "htpm_pack"
        vh_dir = root / "viethan_ads"
        out_json = root / "report.json"
        out_md = root / "captions.md"

        # --- Kịch bản 1 (PASS): Dọc hữu cơ HTPM -14.0 LUFS ---
        f1 = htpm_dir / "261128 HTPM 5 sản phẩm tuổi 25 final.mp4"
        _create_test_mp4(f1, 1080, 1920, use_ffmpeg)
        _write_qc_files(f1, 1080, 1920, verdict="PASS", lufs=-14.0)

        # --- Kịch bản 2 (PASS): Ngang 16:9 HTPM nằm chuẩn trong Ngang\ ---
        f2 = htpm_dir / "Ngang" / "261128 HTPM hành trình chăm sóc sức khỏe phụ nữ final.mp4"
        _create_test_mp4(f2, 1920, 1080, use_ffmpeg)
        _write_qc_files(f2, 1920, 1080, verdict="PASS", lufs=-14.1)

        # --- Kịch bản 3 (FAIL): Sai quy chuẩn đặt tên _FINAL.mp4 ---
        f3 = htpm_dir / "HTPM_5_san_pham_FINAL.mp4"
        _create_test_mp4(f3, 1080, 1920, use_ffmpeg)
        _write_qc_files(f3, 1080, 1920, verdict="PASS", lufs=-14.0)

        # --- Kịch bản 4 (FAIL): Thiếu tệp .qc_pass.json ---
        f4 = htpm_dir / "261128 HTPM thiếu chứng nhận kiểm duyệt final.mp4"
        _create_test_mp4(f4, 1080, 1920, use_ffmpeg)

        # --- Kịch bản 5 (FAIL): .qc_pass.json mang verdict FAIL ---
        f5 = htpm_dir / "261128 HTPM bản chưa đạt kiểm duyệt final.mp4"
        _create_test_mp4(f5, 1080, 1920, use_ffmpeg)
        _write_qc_files(f5, 1080, 1920, verdict="FAIL", auditor_verified=False, lufs=-14.0)

        # --- Kịch bản 6 (FAIL): Lệch dấu vân tay SHA-256 sau khi ký ---
        f6 = htpm_dir / "261128 HTPM tệp bị sửa sau kiểm duyệt final.mp4"
        _create_test_mp4(f6, 1080, 1920, use_ffmpeg)
        _write_qc_files(f6, 1080, 1920, verdict="PASS", lufs=-14.0, tamper_hash=True)

        # --- Kịch bản 7 (FAIL): Bản ngang 16:9 đặt sai ngoài thư mục gốc ---
        f7 = htpm_dir / "261128 HTPM bản ngang đặt sai vị trí final.mp4"
        _create_test_mp4(f7, 1920, 1080, use_ffmpeg)
        _write_qc_files(f7, 1920, 1080, verdict="PASS", lufs=-14.0)

        # --- Kịch bản 8 (FAIL): Bản dọc 9:16 đặt nhầm vào Ngang\ ---
        f8 = htpm_dir / "Ngang" / "261128 HTPM bản dọc đặt nhầm thư mục ngang final.mp4"
        _create_test_mp4(f8, 1080, 1920, use_ffmpeg)
        _write_qc_files(f8, 1080, 1920, verdict="PASS", lufs=-14.0)

        # --- Kịch bản 9 (FAIL): Âm lượng lệch chuẩn hữu cơ (-19.5 LUFS) ---
        f9 = htpm_dir / "261128 HTPM âm lượng quá nhỏ lệch chuẩn final.mp4"
        _create_test_mp4(f9, 1080, 1920, use_ffmpeg)
        _write_qc_files(f9, 1080, 1920, verdict="PASS", lufs=-19.5)

        # Chạy kiểm định trên gói HTPM (9 tệp: 2 PASS, 7 FAIL)
        rep = validate_directory(htpm_dir, brand="htpm", mode="auto", generate_captions=True)
        out_json.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        out_md.write_text(render_captions_markdown(rep), encoding="utf-8")

        reloaded = json.loads(out_json.read_text(encoding="utf-8"))
        assert reloaded["summary"]["total_mp4"] == 9, f"Expected 9 mp4, got {reloaded['summary']['total_mp4']}"
        assert reloaded["summary"]["passed"] == 2, f"Expected 2 passed, got {reloaded['summary']['passed']}"
        assert reloaded["summary"]["failed"] == 7, f"Expected 7 failed, got {reloaded['summary']['failed']}"
        assert reloaded["summary"]["overall_status"] == "FAIL"

        by_name = {Path(r["relative_path"]).name: r for r in reloaded["files"]}

        # Xác minh 2 tệp PASS + bộ Caption SEO
        r1 = by_name[f1.name]
        assert r1["status"] == "PASS", r1["errors"]
        assert r1["platform_readiness"]["tiktok"]["status"] == "READY"
        assert r1["platform_readiness"]["facebook_reels"]["status"] == "READY"
        assert r1["platform_readiness"]["youtube_shorts"]["status"] == "READY"
        assert r1["platform_readiness"]["youtube_16x9"]["status"] == "NOT_APPLICABLE"
        c1 = r1["seo_captions"]
        assert set(c1.keys()) >= {"tiktok", "facebook_reels", "youtube_shorts"}
        assert "#Shorts" in c1["youtube_shorts"]["title"]
        assert len(c1["youtube_shorts"]["title"]) <= 100
        assert len(c1["tiktok"]["hashtags"]) >= 3

        r2 = by_name[f2.name]
        assert r2["status"] == "PASS", r2["errors"]
        assert r2["routing_and_loudness"]["in_ngang_folder"] is True
        assert r2["platform_readiness"]["youtube_16x9"]["status"] == "READY"
        assert r2["platform_readiness"]["tv_showroom"]["status"] == "READY"
        assert "youtube_16x9" in r2["seo_captions"] and "tv_showroom" in r2["seo_captions"]

        # Xác minh đúng mã lỗi cho từng kịch bản FAIL
        def err_codes(fname: str) -> set[str]:
            return {e["code"] for e in by_name[fname]["errors"]}

        assert "FILENAME_UNDERSCORE_FORBIDDEN" in err_codes(f3.name)
        assert "MISSING_QC_PASS_CERT" in err_codes(f4.name)
        assert "QC_VERDICT_NOT_PASS" in err_codes(f5.name)
        assert "QC_FINGERPRINT_HASH_MISMATCH" in err_codes(f6.name)
        assert "HORIZONTAL_OUTSIDE_NGANG_DIR" in err_codes(f7.name)
        assert "VERTICAL_INSIDE_NGANG_DIR" in err_codes(f8.name)
        assert "LOUDNESS_OUT_OF_RANGE" in err_codes(f9.name)

        # --- Kịch bản 10 (PASS): Reels Ads chuyển đổi Việt Hàn (-11.0 LUFS) ---
        f10 = vh_dir / "261128 Việt Hàn tầm soát sức khỏe tổng quát miễn phí final.mp4"
        _create_test_mp4(f10, 1080, 1920, use_ffmpeg)
        _write_qc_files(f10, 1080, 1920, verdict="PASS", lufs=-11.0, true_peak=-0.9)

        rep_vh = validate_directory(vh_dir, brand="viethan", mode="auto", generate_captions=True)
        assert rep_vh["summary"]["overall_status"] == "PASS", rep_vh["files"][0]["errors"]
        vh_rec = rep_vh["files"][0]
        assert vh_rec["routing_and_loudness"]["loudness_profile"]["profile"] == "ads_conversion"
        assert vh_rec["routing_and_loudness"]["loudness_profile"]["target_lufs"] == -11.0
        assert "0779.36.36.79" in vh_rec["seo_captions"]["facebook_reels"]["full_post_text"]

        # Kiểm tra quét trực tiếp vào thư mục con Ngang\
        ngang_only = root / "Ngang"
        f11 = ngang_only / "261128 HTPM giới thiệu thương hiệu chuẩn showroom final.mp4"
        _create_test_mp4(f11, 1920, 1080, use_ffmpeg)
        _write_qc_files(f11, 1920, 1080, verdict="PASS", lufs=-14.0)
        rep_ngang = validate_directory(ngang_only, brand="HTPM", mode="auto", generate_captions=True)
        assert rep_ngang["summary"]["overall_status"] == "PASS", rep_ngang["files"][0]["errors"]
        assert rep_ngang["files"][0]["routing_and_loudness"]["in_ngang_folder"] is True

        assert out_md.is_file() and "# Bộ Caption & Hashtags Chuẩn SEO Đa Nền Tảng" in out_md.read_text(encoding="utf-8")

    print("SELF_TEST_OK")


# =============================================================================
# 8. CLI ENTRYPOINT
# =============================================================================

def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=(
            "Kiểm định gói xuất bản video đa nền tảng chuẩn Full Studio V7 "
            "(TikTok, Facebook Reels, YouTube Shorts, YouTube 16:9 Ngang\\, Màn hình TV Showroom)."
        )
    )
    ap.add_argument("--dir", dest="scan_dir", default="", help="Thư mục thành phẩm cần quét kiểm định.")
    ap.add_argument("--brand", default="", help="Mã hoặc tên thương hiệu chuẩn (VD: HTPM, AVPM, Việt Hàn, Feel Chicken).")
    ap.add_argument(
        "--mode",
        choices=["auto", "organic", "ads"],
        default="auto",
        help="Chế độ ngưỡng LUFS: auto (mặc định), organic (-14.0 LUFS), ads (-11.0 LUFS cho Reels Ads).",
    )
    ap.add_argument(
        "--generate-captions",
        action="store_true",
        help="Tự động sinh bộ Caption + Hashtags + Tags chuẩn SEO theo từng nền tảng.",
    )
    ap.add_argument("--out-json", default="", help="Đường dẫn tệp JSON lưu toàn bộ báo cáo kiểm định và caption SEO.")
    ap.add_argument("--captions-md", default="", help="(Tùy chọn) Đường dẫn tệp Markdown lưu bộ caption sẵn sàng copy.")
    ap.add_argument(
        "--allow-missing-fingerprint",
        action="store_true",
        help="Chuyển lỗi thiếu file_size/sha256_head_tail trong .qc_pass.json thành cảnh báo (chỉ dùng cho tệp cũ).",
    )
    ap.add_argument("--self-test", action="store_true", help="Chạy bộ tự kiểm thử 10 kịch bản và in SELF_TEST_OK.")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_arg_parser()
    args = ap.parse_args(argv)

    if args.self_test:
        run_self_test()
        return 0

    if not args.scan_dir:
        ap.error("Cần truyền --dir <thư mục thành phẩm> hoặc --self-test.")

    report = validate_directory(
        scan_dir=Path(args.scan_dir),
        brand=args.brand or None,
        mode=args.mode,
        generate_captions=bool(args.generate_captions),
        strict_fingerprint=not bool(args.allow_missing_fingerprint),
    )

    if args.out_json:
        out_path = Path(args.out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.captions_md and args.generate_captions:
        md_path = Path(args.captions_md)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_captions_markdown(report), encoding="utf-8")

    print_console_summary(report)
    return 0 if report["summary"]["overall_status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
