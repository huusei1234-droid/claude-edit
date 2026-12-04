"""V18 Camera Lens & Movement Physics Translator for Sora, Google Flow & Gemini Web Pro.

Dịch ghi chú đạo diễn tiếng Việt sang thông số ống kính & chuyển động máy vật lý
chính xác (24mm Wide Steadicam, 35mm Environmental Prime, 40mm Anamorphic T2.0,
50mm Natural Cinema Prime, 85mm f/1.8 Creamy Portrait, 100mm Macro Probe), đồng thời
cưỡng chế toàn bộ chuẩn V18 của Full Studio:
  - Tự khóa "mặt bàn trống gọn gàng" khi cảnh không có SKU_REF hợp lệ (0% hộp giả).
  - Khóa cứng ảnh sản phẩm thật SP_*_CUTOUT.png (đúng tên, chữ ký PNG + kênh Alpha).
  - Cưỡng chế 0% Bling cho thương hiệu AVPM (An Vượng Pharma).
  - Kiểm tra 5 Vùng Đen Cấm 9:16 (1080x1920, vùng an toàn tuyệt đối X=54..884, Y=250..1545).
  - Tách 2 đầu ra độc lập: 9:16 (gốc) và Ngang\\16:9 với tên tệp chuẩn
    "<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4".
"""

from __future__ import annotations

import argparse
import copy
import datetime
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unicodedata
import unittest
import zlib


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


VERSION = "V18-camera-lens-movement-physics-translator"
ENGINES = ("gemini-pro", "flow", "sora")
ASPECT_CHOICES = ("both", "9:16", "16:9")

IDENTIFIER_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")
SP_CUTOUT_NAME_RE = re.compile(r"^SP_[A-Za-z0-9][A-Za-z0-9_-]*_CUTOUT\.png$")
FINAL_FILENAME_RE = re.compile(r"^(?P<date>\d{6}) (?P<body1>.+?) final\.mp4$")

# 5 Vùng Đen Cấm trên khung dọc 9:16 (1080x1920 TikTok x Reels Safe Zone)
VERTICAL_9X16_SAFE_ZONE = {
    "canvas": {"width": 1080, "height": 1920},
    "universal_safe_rect": {"min_x": 54, "max_x": 884, "min_y": 250, "max_y": 1545},
    "upper_safe_rect": {"min_x": 54, "max_x": 1024, "min_y": 250, "max_y": 859},
    "lower_safe_rect": {"min_x": 54, "max_x": 884, "min_y": 860, "max_y": 1545},
    "forbidden_black_zones": {
        "top_header": {"x_min": 0, "x_max": 1080, "y_min": 0, "y_max": 248},
        "bottom_caption": {"x_min": 0, "x_max": 1080, "y_min": 1548, "y_max": 1920},
        "left_gutter": {"x_min": 0, "x_max": 52, "y_min": 0, "y_max": 1920},
        "right_upper_gutter": {"x_min": 1026, "x_max": 1080, "y_min": 0, "y_max": 860},
        "right_interaction_column": {"x_min": 886, "x_max": 1080, "y_min": 860, "y_max": 1548},
    },
}

FRAMES = {
    "9:16": {
        "width": 1080,
        "height": 1920,
        "folder": ".",
        "delivery_key": "9:16",
        "composition_vi": (
            "Khung dọc 9:16 (1080×1920) dàn riêng: giữ gương mặt, ánh mắt, bàn tay và chủ thể chính gọn trong "
            "vùng an toàn X=54..884, Y=250..1545, chừa khoảng thở trên đỉnh (tránh Y<248), đáy (tránh Y>1548) "
            "và cột nút tương tác bên phải nửa dưới (tránh X>884 ở Y>=860)."
        ),
        "composition_en": (
            "Dedicated 9:16 vertical frame (1080x1920): compose face, eyeline, hands and primary subject inside "
            "the universal safe zone X=54..884, Y=250..1545, keeping clear headroom below Y=248, margin above "
            "Y=1548, and keeping lower-right elements left of X=884 for Y>=860."
        ),
    },
    "16:9": {
        "width": 1920,
        "height": 1080,
        "folder": "Ngang",
        "delivery_key": "Ngang\\16:9",
        "composition_vi": (
            "Khung ngang 16:9 (1920×1080, xuất vào thư mục Ngang\\) dàn riêng: mở rộng chiều ngang bối cảnh, "
            "chừa khoảng thở đón hướng nhìn theo quy tắc một phần ba và giữ rõ mốc địa hình hai bên khung."
        ),
        "composition_en": (
            "Dedicated 16:9 widescreen frame (1920x1080, delivered into Ngang\\): utilize lateral breathing room, "
            "compose generous look-space on rule-of-thirds intersections, and anchor spatial landmarks on both flanks."
        ),
    },
}

CLEAN_TABLE_LOCK_PHRASE_VI = "mặt bàn trống gọn gàng"
CLEAN_TABLE_PROMPT_VI = (
    "Khóa mặt bàn trống gọn gàng, tuyệt đối chỉ hiện diện nhân vật và đạo cụ đời thường phi thương mại đã mô tả."
)
CLEAN_TABLE_PROMPT_EN = (
    "Lock a clean, uncluttered empty tabletop, showing only the described people and natural non-commercial everyday props."
)
SKU_ATTACHED_PROMPT_VI = (
    "Khóa chặt 100% nhận diện theo tệp ảnh tách nền SP_*_CUTOUT.png đính kèm ở khóa SKU_REF; "
    "tái hiện đúng tỷ lệ, hình dáng, màu sắc và chữ in gốc, không tự vẽ thêm vật thể hay chữ mới."
)
SKU_ATTACHED_PROMPT_EN = (
    "Strictly anchor 100% product geometry, proportions, colours and printed typography to the attached "
    "SP_*_CUTOUT.png reference bound at SKU_REF; invent no extra containers or fabricated text."
)

# Bộ từ vựng bao bì / sản phẩm thương mại (giữ dấu tiếng Việt để không bắt nhầm họp/hợp/bình tĩnh/gói khám)
PACKAGING_RE = re.compile(
    r"\b(?:"
    r"sku(?:[ _]ref)?|products?|packag(?:ing|es?)|boxes?|box|cartons?|bottles?|"
    r"jars?|vials?|sachets?|pouches?|tubes?|containers?|wrappers?|blisters?|"
    r"cans?|canisters?|labels?|logos?|packshots?|pack shots?|unbranded|unlabell?ed|"
    r"white rectangles?|white cuboids?|display packs?|retail packs?|"
    r"hộp|hop|chai|lọ|lo dung|lo thuy tinh|hũ|hu|tuýp|típ kem|tuyp|lon nước|lon sữa|"
    r"bình đựng|bình xịt|bình thủy tinh|bình nhựa|bình thuốc|bình sữa|"
    r"bao bì|bao bi|gói bột|goi bot|gói nhỏ|goi nho|gói trà|gói thuốc|gói sản phẩm|"
    r"sản phẩm|san pham|nhãn mác|nhan mac|tem nhãn|tem nhan|nhãn sản phẩm|"
    r"túi đựng|tui dung|vỉ thuốc|vi thuoc|khối chữ nhật trắng|khoi chu nhat trang"
    r")\b",
    re.IGNORECASE,
)

# Bộ từ vựng Bling bị cấm tuyệt đối với AVPM (An Vượng Pharma — 0% Bling)
BLING_RE = re.compile(
    r"\b(?:"
    r"bling|glitter|sparkl(?:e|es|ing)|shimmer(?:ing|s)?|gold dust|golden particles?|"
    r"starbursts?|lens flares?|anamorphic flares?|flares?|glints?|twinkl(?:e|es|ing)|"
    r"neon glow|glossy glow|bokeh stars?|"
    r"lấp lánh|ánh kim|kim tuyến|bụi vàng|hạt sáng|hạt vàng|ngôi sao|tia sao|"
    r"lóe sáng|lóe chói|hào quang|phát sáng chói|viền neon|chói lòa|hiệu ứng bling"
    r")\b",
    re.IGNORECASE,
)

AVPM_BRAND_RE = re.compile(r"\b(?:avpm|an\s*vuong(?:\s*pharma)?|an\s*vượng(?:\s*pharma)?)\b", re.IGNORECASE)

# 6 Hồ sơ Ống kính Vật lý chuẩn Điện ảnh V18
LENS_PROFILES = {
    "24mm-wide-steadicam": {
        "id": "24mm-wide-steadicam",
        "label": "24mm Wide Steadicam",
        "focal_length_mm": 24,
        "aperture": "f/2.8",
        "sensor": "Full-Frame 35mm",
        "horizontal_fov_deg": 84.0,
        "recommended_size": "WS",
        "depth_of_field": "Deep spatial depth of field (~1.8m to infinity at f/2.8)",
        "default_movement": "steadicam-glide",
        "optical_vi": (
            "Ống kính 24mm Wide Steadicam khẩu f/2.8 (góc nhìn ngang 84°, cảm biến Full-Frame 35mm): "
            "giữ đường thẳng kiến trúc chuẩn xác, chiều sâu tiền cảnh–hậu cảnh rộng thoáng, parallax chuyển động mạnh "
            "và giữ gương mặt chủ thể cách xa mép khung tối thiểu 18% để không méo phối cảnh."
        ),
        "optical_en": (
            "24mm Wide Steadicam optics at f/2.8 (84° horizontal FoV, Full-Frame 35mm): "
            "rectilinear architectural lines, deep foreground-to-background spatial separation, strong physical motion "
            "parallax, keeping faces at least 18% inside frame borders to avoid wide-angle edge stretch."
        ),
        "keywords": (
            ("24mm", 12), ("24 mm", 12), ("steadicam", 9), ("toàn cảnh", 8), ("đại cảnh", 8),
            ("góc rộng", 7), ("mở không gian", 7), ("đi theo", 6), ("bước theo", 6), ("theo chân", 6),
            ("dẫn lối", 6), ("hành lang", 5), ("bước vào", 5), ("mặt tiền", 5), ("kiến trúc", 5),
            ("toàn bộ không gian", 7), ("wide", 5), ("ws", 5), ("ews", 5),
        ),
    },
    "85mm-creamy-portrait": {
        "id": "85mm-creamy-portrait",
        "label": "85mm f/1.8 Creamy Portrait",
        "focal_length_mm": 85,
        "aperture": "f/1.8",
        "sensor": "Full-Frame 35mm",
        "horizontal_fov_deg": 28.5,
        "recommended_size": "CU",
        "depth_of_field": "Shallow portrait depth of field (12–25cm locked on near iris)",
        "default_movement": "tripod-locked",
        "optical_vi": (
            "Ống kính 85mm f/1.8 Creamy Portrait (góc nhìn ngang 28.5°, cảm biến Full-Frame 35mm): "
            "nén tiêu cự telephoto tôn đường nét khuôn mặt tự nhiên, độ sâu trường ảnh mỏng 12–25cm khóa chính xác "
            "vào con ngươi mắt gần máy, xóa phông hậu cảnh tan mịn kem mượt mà không gắt viền."
        ),
        "optical_en": (
            "85mm f/1.8 Creamy Portrait prime (28.5° horizontal FoV, Full-Frame 35mm): "
            "flattering telephoto facial compression, shallow 12–25cm depth of field locked razor-sharp on the near "
            "iris and eyelashes, melting background elements into smooth, creamy circular bokeh."
        ),
        "keywords": (
            ("85mm", 12), ("85 mm", 12), ("f/1.8", 9), ("creamy", 8), ("chân dung", 9), ("cận mặt", 9),
            ("xóa phông", 8), ("mịn nền", 7), ("biểu cảm", 7), ("ánh mắt", 7), ("nụ cười", 6),
            ("cô lập nhân vật", 7), ("portrait", 7), ("bokeh", 5), ("cận cảnh khuôn mặt", 9),
            ("cận cảnh", 5), ("cận", 4), ("cu", 5),
        ),
    },
    "100mm-macro-probe": {
        "id": "100mm-macro-probe",
        "label": "100mm Macro Probe",
        "focal_length_mm": 100,
        "aperture": "f/2.8",
        "sensor": "Full-Frame 35mm Macro Barrel",
        "horizontal_fov_deg": 24.0,
        "recommended_size": "ECU",
        "depth_of_field": "Razor-thin 2–6mm optical focus plane at 1:1 magnification",
        "default_movement": "macro-probe-push",
        "optical_vi": (
            "Ống kính 100mm Macro Probe khẩu f/2.8 (phóng đại cận 1:1, góc nhìn 24°, mặt phẳng nét siêu mỏng 2–6mm): "
            "ống thăm dò quang học đi sát bề mặt vật liệu ở cự ly vài centimet, tái hiện sắc nét vi kết cấu, sức căng "
            "bề mặt chất lỏng, khúc xạ quang học và độ bóng thực tế không nháy hình."
        ),
        "optical_en": (
            "100mm Macro Probe optical barrel at f/2.8 (near 1:1 magnification, 24° FoV, razor-thin 2–6mm focus plane): "
            "skims centimetres above tactile textures to resolve micro-surfaces, fluid surface tension, optical "
            "refraction and realistic material grain with zero focus hunting."
        ),
        "keywords": (
            ("100mm", 12), ("100 mm", 12), ("macro", 11), ("probe", 11), ("đặc tả", 9), ("siêu cận", 9),
            ("luồn sát", 8), ("giọt serum", 8), ("sợi yến", 8), ("viên nang", 8), ("bột tan", 8),
            ("từng giọt", 7), ("vỏ giòn", 7), ("khói trà", 7), ("hạt nước", 7), ("kết cấu", 6),
            ("chất liệu", 5), ("bề mặt da", 7), ("lỗ chân lông", 7), ("ecu", 6),
        ),
    },
    "35mm-environmental": {
        "id": "35mm-environmental",
        "label": "35mm Environmental Prime",
        "focal_length_mm": 35,
        "aperture": "f/2.0",
        "sensor": "Full-Frame 35mm",
        "horizontal_fov_deg": 63.0,
        "recommended_size": "MLS",
        "depth_of_field": "Moderate contextual depth of field (~0.8–3.0m)",
        "default_movement": "controlled-handheld",
        "optical_vi": (
            "Ống kính 35mm Environmental Prime khẩu f/2.0 (góc nhìn 63°, cảm biến Full-Frame 35mm): "
            "phối cảnh gần mắt người nhìn thực tế, đọc trọn vẹn ngôn ngữ cơ thể cùng bối cảnh làm việc xung quanh "
            "với độ chuyển nét êm mượt."
        ),
        "optical_en": (
            "35mm Environmental Prime at f/2.0 (63° horizontal FoV, Full-Frame 35mm): "
            "grounded documentary perspective reading full upper-body gestures together with room context and gentle "
            "background separation."
        ),
        "keywords": (
            ("35mm", 12), ("35 mm", 12), ("trung toàn", 8), ("đời thường", 6), ("phóng sự", 6),
            ("bối cảnh phòng", 6), ("ngồi làm việc", 5), ("mls", 6),
        ),
    },
    "50mm-natural-prime": {
        "id": "50mm-natural-prime",
        "label": "50mm Natural Cinema Prime",
        "focal_length_mm": 50,
        "aperture": "f/2.0",
        "sensor": "Full-Frame 35mm",
        "horizontal_fov_deg": 47.0,
        "recommended_size": "MS",
        "depth_of_field": "Balanced medium depth of field (~0.4–1.2m)",
        "default_movement": "tripod-locked",
        "optical_vi": (
            "Ống kính 50mm Natural Cinema Prime khẩu f/2.0 (góc nhìn 47°, cảm biến Full-Frame 35mm): "
            "tỷ lệ hình học gương mặt và không gian chuẩn xác 0% méo hình, cân bằng giữa nét mặt tư vấn và chiều sâu "
            "căn phòng phía sau."
        ),
        "optical_en": (
            "50mm Natural Cinema Prime at f/2.0 (47° horizontal FoV, Full-Frame 35mm): "
            "truthful human-eye geometry with zero facial distortion, balancing dialogue clarity and natural room depth."
        ),
        "keywords": (
            ("50mm", 12), ("50 mm", 12), ("trung cảnh", 7), ("trung cận", 7), ("ngồi bàn", 6),
            ("tư vấn", 5), ("chia sẻ", 4), ("tự nhiên", 4), ("ngang tầm mắt", 6), ("đối thoại", 5),
            ("ms", 5), ("mcu", 5),
        ),
    },
    "40mm-anamorphic": {
        "id": "40mm-anamorphic",
        "label": "40mm Anamorphic T2.0",
        "focal_length_mm": 40,
        "aperture": "T2.0",
        "sensor": "Full-Frame 2x Anamorphic",
        "horizontal_fov_deg": 57.0,
        "recommended_size": "MS",
        "depth_of_field": "Cinematic oval-bokeh separation (~0.5–1.6m)",
        "default_movement": "slow-dolly-in",
        "optical_vi": (
            "Ống kính 40mm Anamorphic T2.0 (nén quang học điện ảnh, góc nhìn 57°): "
            "chuyển nét mượt giàu chiều sâu, hậu cảnh nhòe hình bầu dục nhẹ nhàng, giữ độ tương phản trung thực "
            "và ánh sáng có nguồn vật lý rõ ràng."
        ),
        "optical_en": (
            "40mm Anamorphic T2.0 cinema prime (57° horizontal FoV): "
            "cinematic dimensional focus roll-off with restrained oval bokeh and clean, physically motivated contrast."
        ),
        "keywords": (
            ("40mm", 12), ("40 mm", 12), ("anamorphic", 11), ("bầu dục", 7), ("tvc điện ảnh", 7),
        ),
    },
}

LENS_OVERRIDE_ALIASES = {
    "24": "24mm-wide-steadicam",
    "24mm": "24mm-wide-steadicam",
    "24mm wide steadicam": "24mm-wide-steadicam",
    "24mm-wide-steadicam": "24mm-wide-steadicam",
    "35": "35mm-environmental",
    "35mm": "35mm-environmental",
    "35mm-environmental": "35mm-environmental",
    "40": "40mm-anamorphic",
    "40mm": "40mm-anamorphic",
    "40mm-anamorphic": "40mm-anamorphic",
    "50": "50mm-natural-prime",
    "50mm": "50mm-natural-prime",
    "50mm-natural-prime": "50mm-natural-prime",
    "85": "85mm-creamy-portrait",
    "85mm": "85mm-creamy-portrait",
    "85mm f/1.8 creamy portrait": "85mm-creamy-portrait",
    "85mm-creamy-portrait": "85mm-creamy-portrait",
    "100": "100mm-macro-probe",
    "100mm": "100mm-macro-probe",
    "100mm macro probe": "100mm-macro-probe",
    "100mm-macro-probe": "100mm-macro-probe",
}

# 10 Hồ sơ Chuyển động Máy Vật lý chuẩn V18
MOVEMENT_PROFILES = {
    "steadicam-glide": {
        "id": "steadicam-glide",
        "label_vi": "Lướt Steadicam cách ly 3 trục bám nhân vật",
        "label_en": "3-axis isolated Steadicam tracking glide",
        "rig_type": "Mechanical Steadicam Vest / 3-Axis Gimbal",
        "velocity_mps": "0.9–1.2 m/s matched to walking cadence",
        "inertia_curve": "smooth damped acceleration with zero vertical step bob, soft settle on actor mark",
        "parallax_strength": "high",
        "can_cross_axis": True,
        "physics_vi": (
            "Lướt Steadicam cách ly rung 3 trục ở vận tốc 0.9–1.2 m/s khớp nhịp bước chân, triệt tiêu hoàn toàn "
            "nhấp nhô dọc, tạo parallax tiền–hậu cảnh mượt mà và hãm êm đúng điểm dừng của nhân vật."
        ),
        "physics_en": (
            "3-axis isolated Steadicam tracking glide at 0.9–1.2 m/s matched to walking cadence, zero vertical "
            "footstep bob, crisp foreground-to-background parallax, easing to a damped settle on the actor's mark."
        ),
        "keywords": (
            ("steadicam", 11), ("đi theo", 9), ("bước theo", 9), ("theo chân", 9),
            ("lướt theo", 8), ("bám bước", 8), ("dẫn lối", 7), ("đi dọc", 7), ("dẫn vào", 6),
        ),
    },
    "slow-dolly-in": {
        "id": "slow-dolly-in",
        "label_vi": "Dolly ray cơ giới tiến chậm",
        "label_en": "Motorized steel-track slow dolly-in",
        "rig_type": "Rubber-Wheeled Dolly on Precision Steel Track",
        "velocity_mps": "0.15–0.35 m/s along optical Z-axis",
        "inertia_curve": "gradual S-curve ease-in and ease-out, true optical perspective shift (0% digital zoom)",
        "parallax_strength": "medium",
        "can_cross_axis": True,
        "physics_vi": (
            "Dolly tiến chậm trên ray thép 0.15–0.35 m/s dọc trục quang học, mở rộng phối cảnh vật lý thực thụ "
            "(tuyệt đối không phóng to kỹ thuật số), gia tốc khởi động và hãm dừng theo đường cong chữ S êm dịu."
        ),
        "physics_en": (
            "Slow motorized steel-track dolly-in at 0.15–0.35 m/s along the optical Z-axis, true physical "
            "perspective expansion (zero digital crop/zoom), smooth S-curve acceleration and gentle settle."
        ),
        "keywords": (
            ("dolly vào", 10), ("dolly tiến", 10), ("dolly-in", 10), ("đẩy máy vào", 9),
            ("tiến chậm", 8), ("đẩy nhẹ vào", 9), ("tiến vào", 7), ("nhấn cảm xúc", 6), ("push in", 8),
        ),
    },
    "slow-dolly-out": {
        "id": "slow-dolly-out",
        "label_vi": "Dolly ray lùi chậm mở bối cảnh",
        "label_en": "Motorized steel-track slow dolly-out reveal",
        "rig_type": "Rubber-Wheeled Dolly on Precision Steel Track",
        "velocity_mps": "0.20–0.40 m/s rearward along Z-axis",
        "inertia_curve": "steady rearward glide opening room geometry while holding eyeline anchor",
        "parallax_strength": "medium",
        "can_cross_axis": True,
        "physics_vi": (
            "Dolly lùi chậm trên ray 0.20–0.40 m/s để mở rộng dần địa hình căn phòng xung quanh chủ thể, "
            "giữ nguyên đường chân trời thẳng và quán tính trượt đều không giật."
        ),
        "physics_en": (
            "Steady rearward steel-track dolly-out at 0.20–0.40 m/s progressively unveiling surrounding room "
            "geography while preserving level horizon and unbroken momentum."
        ),
        "keywords": (
            ("dolly lùi", 10), ("dolly-out", 10), ("lùi máy", 9), ("rút máy", 9),
            ("lùi chậm", 8), ("mở rộng dần", 7), ("pull out", 8),
        ),
    },
    "parallax-orbit-arc": {
        "id": "parallax-orbit-arc",
        "label_vi": "Chạy cung tròn Parallax Orbit",
        "label_en": "Curved track parallax orbit arc",
        "rig_type": "Curved Dolly Track / Stabilized Orbit Rig",
        "velocity_mps": "25°–45° constant-radius orbital arc",
        "inertia_curve": "constant angular velocity with counter-rotating background parallax",
        "parallax_strength": "high",
        "can_cross_axis": True,
        "physics_vi": (
            "Máy chạy cung tròn góc 25°–45° ở bán kính cố định quanh tâm chủ thể, tiền cảnh và hậu cảnh xoay ngược "
            "chiều tạo chiều sâu nổi khối rõ rệt, giữ trục mắt cân bằng tuyệt đối."
        ),
        "physics_en": (
            "Constant-radius 25°–45° curved orbital arc pivoting around the subject, producing crisp counter-rotating "
            "foreground/background parallax while holding rock-solid horizon level."
        ),
        "keywords": (
            ("orbit", 10), ("chạy cung", 10), ("quay vòng", 9), ("lượn vòng", 9),
            ("xoay quanh", 9), ("arc", 8), ("vòng cung", 8),
        ),
    },
    "macro-probe-push": {
        "id": "macro-probe-push",
        "label_vi": "Đẩy ray cơ giới Macro Probe siêu êm",
        "label_en": "Vibration-isolated motorized Macro Probe push",
        "rig_type": "Motorized Precision Macro Slider + Probe Tube",
        "velocity_mps": "0.03–0.08 m/s micro-rail glide",
        "inertia_curve": "vibration-free linear micro-motion with locked focal tracking",
        "parallax_strength": "micro-high",
        "can_cross_axis": False,
        "physics_vi": (
            "Trượt ray cơ giới Macro Probe chống rung ở vận tốc siêu chậm 0.03–0.08 m/s, đầu ống kính đi là là "
            "sát mặt vật liệu mà không dao động nét, lộ rõ chiều sâu vi mô của chất liệu."
        ),
        "physics_en": (
            "Vibration-isolated motorized macro probe push at 0.03–0.08 m/s, optical barrel skimming millimetres "
            "above surface textures with micro-parallax precision and zero rail chatter."
        ),
        "keywords": (
            ("luồn sát", 10), ("trượt macro", 10), ("đẩy probe", 10), ("ray macro", 10),
            ("bay là là", 9), ("sát bề mặt", 8), ("đi xuyên qua", 8), ("macro-probe", 10),
        ),
    },
    "rack-focus-pull": {
        "id": "rack-focus-pull",
        "label_vi": "Kéo nét cơ học Rack Focus",
        "label_en": "Damped mechanical follow-focus rack pull",
        "rig_type": "Locked Fluid-Head Tripod + Follow Focus Gear",
        "velocity_mps": "0.0 m/s camera body; 0.8–1.2s smooth focus ring transition",
        "inertia_curve": "stationary frame with damped optical focus transfer across depth planes",
        "parallax_strength": "none",
        "can_cross_axis": False,
        "physics_vi": (
            "Thân máy khóa cố định trên chân dầu, vòng nét cơ học xoay êm trong 0.8–1.2 giây chuyển mặt phẳng nét "
            "từ tiền cảnh sang chủ thể chính, giữ hơi thở quang học tự nhiên."
        ),
        "physics_en": (
            "Locked-off camera body with damped mechanical follow-focus smoothly pulling focus over 0.8–1.2s from "
            "foreground plane onto the primary focal target with organic lens breathing."
        ),
        "keywords": (
            ("kéo nét", 11), ("chuyển nét", 10), ("lấy nét từ", 9), ("rack focus", 11),
            ("mờ sang rõ", 9), ("đổi tiêu điểm", 9),
        ),
    },
    "lateral-truck-slider": {
        "id": "lateral-truck-slider",
        "label_vi": "Trượt ngang Slider / Truck",
        "label_en": "Precision horizontal slider lateral truck",
        "rig_type": "Heavy Carbon Slider / Track Truck",
        "velocity_mps": "0.18–0.35 m/s perpendicular to subject plane",
        "inertia_curve": "linear horizontal momentum revealing layered depth via foreground wipe",
        "parallax_strength": "high",
        "can_cross_axis": True,
        "physics_vi": (
            "Trượt ngang trên thanh slider 0.18–0.35 m/s song song mặt phẳng chủ thể, lớp tiền cảnh lướt chậm "
            "qua mép khung để mở lộ không gian có chiều sâu nhiều lớp."
        ),
        "physics_en": (
            "Precision horizontal slider truck at 0.18–0.35 m/s parallel to the subject plane, using a slow "
            "foreground wipe to unveil multi-layered spatial depth."
        ),
        "keywords": (
            ("trượt ngang", 10), ("lướt ngang", 10), ("slider", 10), ("truck", 9),
            ("quét ngang", 8), ("trượt ray ngang", 10),
        ),
    },
    "crane-jib-reveal": {
        "id": "crane-jib-reveal",
        "label_vi": "Hạ / nâng cần cẩu Crane Jib",
        "label_en": "Counterweighted crane/jib vertical arc reveal",
        "rig_type": "Counterweighted Jib Arm / Studio Crane",
        "velocity_mps": "0.35–0.65 m/s damped vertical arc with pitch compensation",
        "inertia_curve": "weighted gravity-balanced arc landing cleanly on subject horizon",
        "parallax_strength": "high",
        "can_cross_axis": True,
        "physics_vi": (
            "Cần jib đối trọng hạ/nâng theo đường cong dọc 0.35–0.65 m/s kết hợp bù góc nghiêng mượt mà, "
            "mở từ tổng thể kiến trúc rồi hạ điểm nhìn đúng tầm mắt chủ thể."
        ),
        "physics_en": (
            "Counterweighted jib/crane vertical arc at 0.35–0.65 m/s with smooth pitch compensation, transitioning "
            "from architectural overview down onto eye-level subject alignment."
        ),
        "keywords": (
            ("hạ cần", 10), ("nâng cần", 10), ("crane", 10), ("jib", 10),
            ("từ trên xuống", 8), ("từ dưới lên", 8), ("cần cẩu", 10), ("từ trên cao", 7),
        ),
    },
    "controlled-handheld": {
        "id": "controlled-handheld",
        "label_vi": "Cầm tay vai máy có kiểm soát",
        "label_en": "Weighted shoulder-rig controlled handheld",
        "rig_type": "6kg Balanced Cinema Shoulder Rig",
        "velocity_mps": "micro-drift <1.5° natural operator breathing",
        "inertia_curve": "heavy-mass organic micro-motion, zero high-frequency smartphone jitter",
        "parallax_strength": "low",
        "can_cross_axis": True,
        "physics_vi": (
            "Máy vác vai trọng lượng ~6kg tạo nhịp thở chuyển động hữu cơ cực nhẹ (<1.5°), tạo cảm giác chân thực "
            "nhưng tuyệt đối không rung lắc giật cục kiểu điện thoại cầm tay."
        ),
        "physics_en": (
            "Balanced ~6kg cinema shoulder rig imparting subtle organic breathing (<1.5° drift) for documentary "
            "immediacy while eliminating high-frequency smartphone shake."
        ),
        "keywords": (
            ("cầm tay", 10), ("handheld", 10), ("rung nhẹ", 9), ("vai máy", 9), ("phóng sự", 6),
        ),
    },
    "tripod-locked": {
        "id": "tripod-locked",
        "label_vi": "Khóa cố định trên chân máy đầu dầu",
        "label_en": "Locked-off heavy fluid-head tripod",
        "rig_type": "Heavy Cinema Tripod + Fluid Head Locked",
        "velocity_mps": "0.0 m/s static lock",
        "inertia_curve": "completely rigid frame; motion driven solely by subject action and physics",
        "parallax_strength": "none",
        "can_cross_axis": False,
        "physics_vi": (
            "Máy khóa cứng hoàn toàn trên chân đầu dầu vững chắc (0% rung trôi khung hình); mọi chuyển động trong "
            "cảnh đến hoàn toàn từ cử chỉ, nét mặt nhân vật và vật lý môi trường."
        ),
        "physics_en": (
            "Locked-off heavy fluid-head cinema tripod (zero camera drift); all frame energy comes strictly from "
            "subject gestures, facial micro-expressions and authentic ambient physics."
        ),
        "keywords": (
            ("cố định", 10), ("đứng yên", 9), ("chân máy", 9), ("khóa khung", 10),
            ("locked", 10), ("tĩnh", 7), ("ngồi bàn", 5),
        ),
    },
}

ENGINE_CONTRACTS = {
    "gemini-pro": {
        "display_name": "Gemini Web Pro",
        "video_mode": "single-take-prompt",
        "max_reference_ingredients": 3,
        "allowed_durations": (5, 8),
        "note_vi": (
            "Chế độ Gemini Web Pro: giữ đúng một hành động chính quan sát được và một đường máy vật lý nhất quán "
            "trong trọn cú quay; không chuyển cảnh cắt ghép giữa chừng."
        ),
        "note_en": (
            "Gemini Web Pro mode: commit to one observable primary action and one clean, unbroken physical camera "
            "trajectory across the entire clip with zero mid-clip cuts."
        ),
    },
    "flow": {
        "display_name": "Google Flow Veo (Chế độ Thành phần / Ingredients)",
        "video_mode": "reference",
        "max_reference_ingredients": 3,
        "account_priority": ["capcutvid274@gmail.com", "hangndna@gmail.com"],
        "note_vi": (
            "Chế độ Google Flow Thành phần (videoMode=reference, tối đa 3 @mention Ingredients, không dùng Khung hình "
            "đầu/cuối): neo mốc ánh sáng, trục hành động và hình thể xuyên suốt thời lượng tối ưu."
        ),
        "note_en": (
            "Google Flow Ingredients mode (videoMode=reference, max 3 reference ingredients, never start/end frame "
            "interpolation): anchor lighting, eyeline axis and spatial geometry cleanly across the trimmed duration."
        ),
    },
    "sora": {
        "display_name": "OpenAI Sora Plus (sora-driver.js)",
        "video_mode": "continuous-beat-take",
        "max_reference_ingredients": 2,
        "allowed_durations": (5, 10),
        "note_vi": (
            "Chế độ OpenAI Sora Plus: một cú máy liền mạch chia rõ nhịp khởi phát → cao trào hành động → điểm hãm "
            "êm ái, giữ trọng lượng vật lý và quán tính chân thực."
        ),
        "note_en": (
            "OpenAI Sora Plus mode: one continuous take structured into clear onset → primary action beat → "
            "damped settle, maintaining grounded physical inertia and natural contact weight."
        ),
    },
}

LIGHT_DIRECTION_MAP = {
    "set-left": ("từ bên trái khung bối cảnh", "from set left"),
    "set-right": ("từ bên phải khung bối cảnh", "from set right"),
    "set-back": ("từ phía sau ngược sáng", "from behind (motivated backlight)"),
    "overhead": ("từ phía trên xuống", "from overhead"),
    "set-front": ("từ phía trước chếch 45°", "from 45° front key"),
}

LIGHT_QUALITY_MAP = {
    "soft": ("ánh sáng mềm tản mịn", "soft diffused light"),
    "hard": ("ánh sáng định hướng sắc nét", "crisp directional light"),
}


def normalize_for_scan(text: str) -> str:
    """Normalize UTF-8 text preserving Vietnamese diacritics for accurate lexical scanning."""
    normalized = unicodedata.normalize("NFKC", text.casefold())
    normalized = "".join(ch for ch in normalized if unicodedata.category(ch) != "Cf")
    return " ".join(re.findall(r"[^\W_]+(?:/\d+(?:\.\d+)?)?", normalized))


def packaging_hits(text: str) -> list[str]:
    return sorted({m.group(0).strip() for m in PACKAGING_RE.finditer(normalize_for_scan(text))})


def bling_hits(text: str) -> list[str]:
    return sorted({m.group(0).strip() for m in BLING_RE.finditer(normalize_for_scan(text))})


def is_avpm_brand(brand: str | None) -> bool:
    if not brand:
        return False
    return bool(AVPM_BRAND_RE.search(unicodedata.normalize("NFKC", brand)))


def scrub_pattern_terms(text: str, pattern: re.Pattern[str]) -> tuple[str, list[str]]:
    """Remove forbidden lexical hits cleanly without leaving broken punctuation."""
    if not text:
        return "", []
    hits = sorted({m.group(0).strip() for m in pattern.finditer(text)})
    if not hits:
        return " ".join(text.split()), []
    cleaned = pattern.sub("", text)
    cleaned = re.sub(r"\s*([,;:.!?])\s*", r"\1 ", cleaned)
    cleaned = re.sub(r"([,;:])(?:\s*[,;:])+", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,;:-")
    return cleaned, hits


def validate_sp_cutout_sku(value: str | None, base_dir: Path) -> dict:
    """Validate local SP_*_CUTOUT.png reference (naming, existence, PNG signature, alpha channel)."""
    if value is None or not str(value).strip():
        return {
            "status": "no_sku_clean_table",
            "packaging_allowed": False,
            "clean_table_locked": True,
            "clean_table_lock_phrase": CLEAN_TABLE_LOCK_PHRASE_VI,
            "path": None,
            "reason": "Không khai báo SKU_REF: tự động khóa 'mặt bàn trống gọn gàng' (0% bao bì tự sinh).",
        }
    raw = str(value).strip()
    if re.match(r"^[a-zA-Z]+://", raw):
        return {
            "status": "rejected_clean_table_fallback",
            "packaging_allowed": False,
            "clean_table_locked": True,
            "clean_table_lock_phrase": CLEAN_TABLE_LOCK_PHRASE_VI,
            "path": raw,
            "reason": "SKU_REF phải là tệp cục bộ SP_*_CUTOUT.png, không chấp nhận URL.",
        }
    path = Path(raw)
    if not path.is_absolute():
        path = (base_dir / path).resolve()
    else:
        path = path.resolve()

    if not SP_CUTOUT_NAME_RE.fullmatch(path.name):
        return {
            "status": "rejected_clean_table_fallback",
            "packaging_allowed": False,
            "clean_table_locked": True,
            "clean_table_lock_phrase": CLEAN_TABLE_LOCK_PHRASE_VI,
            "path": str(path),
            "reason": (
                f"Tên tệp '{path.name}' không đạt chuẩn khóa SP_*_CUTOUT.png; "
                "đã hạ về chế độ khóa 'mặt bàn trống gọn gàng'."
            ),
        }
    if not path.is_file():
        return {
            "status": "rejected_clean_table_fallback",
            "packaging_allowed": False,
            "clean_table_locked": True,
            "clean_table_lock_phrase": CLEAN_TABLE_LOCK_PHRASE_VI,
            "path": str(path),
            "reason": f"Không tìm thấy tệp SKU_REF cục bộ: {path.name}; đã khóa 'mặt bàn trống gọn gàng'.",
        }
    data = path.read_bytes()
    valid_sig = (
        len(data) >= 33
        and data.startswith(b"\x89PNG\r\n\x1a\n")
        and data[12:16] == b"IHDR"
        and data.endswith(b"IEND\xaeB`\x82")
    )
    if not valid_sig:
        return {
            "status": "rejected_clean_table_fallback",
            "packaging_allowed": False,
            "clean_table_locked": True,
            "clean_table_lock_phrase": CLEAN_TABLE_LOCK_PHRASE_VI,
            "path": str(path),
            "reason": f"Chữ ký nhị phân PNG của '{path.name}' không hợp lệ; đã khóa 'mặt bàn trống gọn gàng'.",
        }
    width, height = struct.unpack(">II", data[16:24])
    color_type = data[25]
    has_alpha = color_type in (4, 6) or (color_type == 3 and b"tRNS" in data)
    if width <= 0 or height <= 0 or not has_alpha:
        return {
            "status": "rejected_clean_table_fallback",
            "packaging_allowed": False,
            "clean_table_locked": True,
            "clean_table_lock_phrase": CLEAN_TABLE_LOCK_PHRASE_VI,
            "path": str(path),
            "reason": (
                f"Tệp '{path.name}' thiếu kênh tách nền Alpha (PNG color_type={color_type}); "
                "cần ảnh SP_*_CUTOUT.png nền trong suốt, đã khóa 'mặt bàn trống gọn gàng'."
            ),
        }
    return {
        "status": "accepted",
        "packaging_allowed": True,
        "clean_table_locked": False,
        "clean_table_lock_phrase": None,
        "path": str(path),
        "dimensions": {"width": width, "height": height, "color_type": color_type, "has_alpha": True},
        "reason": f"Khóa SKU_REF hợp lệ ({path.name}, {width}×{height}px, Alpha OK).",
    }


def validate_overlay_rect_9x16(x: int | float, y: int | float, width: int | float, height: int | float) -> dict:
    """Check whether a bounding box (x, y, width, height) violates any of the 5 forbidden 9:16 black zones."""
    if width <= 0 or height <= 0:
        raise ValueError("Chiều rộng và chiều cao vùng overlay phải > 0")
    x1, y1 = float(x), float(y)
    x2, y2 = x1 + float(width), y1 + float(height)
    violations: list[str] = []
    if x1 < 0 or y1 < 0 or x2 > 1080 or y2 > 1920:
        violations.append("out_of_canvas_1080x1920")
    if y1 < 248:
        violations.append("top_header (Y < 248)")
    if y2 > 1548:
        violations.append("bottom_caption (Y > 1548)")
    if x1 < 52:
        violations.append("left_gutter (X < 52)")
    if y1 < 860 and x2 > 1026:
        violations.append("right_upper_gutter (X > 1026 at Y < 860)")
    if y2 > 860 and y1 < 1548 and x2 > 886:
        violations.append("right_interaction_column (X > 886 at 860 <= Y <= 1548)")
    in_universal = (x1 >= 54 and x2 <= 884 and y1 >= 250 and y2 <= 1545)
    return {
        "rect": {"x": x1, "y": y1, "width": float(width), "height": float(height), "x2": x2, "y2": y2},
        "valid": len(violations) == 0,
        "inside_universal_safe_box": in_universal,
        "violations": violations,
    }


def validate_final_filename(filename: str) -> dict:
    """Validate Full Studio V18 naming rule: '<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4'."""
    name = Path(filename).name
    errors: list[str] = []
    match = FINAL_FILENAME_RE.fullmatch(name)
    if not match:
        errors.append("Phải đúng định dạng '<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4'.")
    else:
        yymmdd = match.group("date")
        try:
            datetime.datetime.strptime("20" + yymmdd, "%Y%m%d")
        except ValueError:
            errors.append(f"Ngày YYMMDD không hợp lệ: '{yymmdd}'.")
        body = match.group("body1").strip()
        if "_" in body:
            errors.append("Không dùng dấu gạch dưới '_' trong tên tệp bàn giao Final.")
        tokens = body.split()
        if len(tokens) < 2:
            errors.append("Cần đủ '<Thương hiệu> <tên nội dung tiếng Việt>'.")
        else:
            title_part = " ".join(tokens[1:])
            letters = [ch for ch in title_part if ch.isalpha()]
            if letters and all(ch.isupper() for ch in letters):
                errors.append("Không viết IN HOA toàn bộ tiêu đề nội dung.")
    return {"filename": name, "valid": len(errors) == 0, "errors": errors}


def build_delivery_filenames(brand: str, title_vi: str, date_yymmdd: str, aspect: str = "both") -> dict:
    """Construct validated 9:16 (root) and 16:9 (Ngang\\) output paths."""
    brand_clean = " ".join(brand.split())
    title_clean = " ".join(title_vi.split())
    if not brand_clean or not title_clean:
        raise ValueError("Cần đầy đủ 'brand' và 'title_vi' để lập tên tệp chuẩn V18.")
    base_name = f"{date_yymmdd} {brand_clean} {title_clean} final.mp4"
    check = validate_final_filename(base_name)
    if not check["valid"]:
        raise ValueError(f"Tên tệp Final không đạt chuẩn V18 ({base_name}): {'; '.join(check['errors'])}")
    plan: dict[str, dict] = {}
    aspects = ("9:16", "16:9") if aspect == "both" else (aspect,)
    for ratio in aspects:
        meta = FRAMES[ratio]
        rel_path = base_name if meta["folder"] == "." else f"{meta['folder']}\\{base_name}"
        plan[meta["delivery_key"]] = {
            "aspect_ratio": ratio,
            "folder": meta["folder"],
            "width": meta["width"],
            "height": meta["height"],
            "filename": base_name,
            "relative_path": rel_path,
        }
    return plan


def calc_optimal_generate_seconds(duration_seconds: float, engine: str) -> int:
    """Compute credit-optimal clip generation duration for the chosen video engine."""
    if engine == "flow":
        return int(min(8, max(3, math.ceil(duration_seconds))))
    if engine == "gemini-pro":
        return 5 if duration_seconds <= 5.0 else 8
    if engine == "sora":
        return 5 if duration_seconds <= 5.0 else 10
    raise ValueError(f"Engine không hợp lệ: {engine}")


def translate_lens(note_vi: str, context_vi: str = "", lens_override: str | None = None) -> tuple[dict, list[str]]:
    """Select the exact physical lens profile from Vietnamese director notes."""
    if lens_override is not None and str(lens_override).strip():
        key = LENS_OVERRIDE_ALIASES.get(str(lens_override).strip().lower())
        if not key:
            raise ValueError(f"lens_override không hợp lệ: '{lens_override}'")
        return LENS_PROFILES[key], [f"override:{lens_override}"]

    primary = normalize_for_scan(note_vi)
    secondary = normalize_for_scan(context_vi)
    scores: dict[str, int] = {k: 0 for k in LENS_PROFILES}
    matched: dict[str, list[str]] = {k: [] for k in LENS_PROFILES}

    for profile_id, profile in LENS_PROFILES.items():
        for kw, weight in profile["keywords"]:
            kw_pat = re.compile(rf"(?<!\w){re.escape(kw)}(?!\w)", re.IGNORECASE)
            if kw_pat.search(primary):
                scores[profile_id] += weight * 2
                matched[profile_id].append(kw)
            elif secondary and kw_pat.search(secondary):
                scores[profile_id] += weight
                matched[profile_id].append(f"ctx:{kw}")

    best_id = max(scores, key=lambda pid: (scores[pid], pid == "50mm-natural-prime"))
    if scores[best_id] == 0:
        return LENS_PROFILES["50mm-natural-prime"], ["default:50mm-natural-prime"]
    return LENS_PROFILES[best_id], matched[best_id]


def translate_movement(
    note_vi: str,
    context_vi: str,
    lens_profile: dict,
    movement_override: str | None = None,
) -> tuple[dict, list[str]]:
    """Select the physical camera movement rig & inertia profile from Vietnamese notes."""
    if movement_override is not None and str(movement_override).strip():
        key = str(movement_override).strip().lower()
        if key not in MOVEMENT_PROFILES:
            raise ValueError(f"movement_override không hợp lệ: '{movement_override}'")
        return MOVEMENT_PROFILES[key], [f"override:{key}"]

    primary = normalize_for_scan(note_vi)
    secondary = normalize_for_scan(context_vi)
    scores: dict[str, int] = {k: 0 for k in MOVEMENT_PROFILES}
    matched: dict[str, list[str]] = {k: [] for k in MOVEMENT_PROFILES}

    for move_id, profile in MOVEMENT_PROFILES.items():
        for kw, weight in profile["keywords"]:
            kw_pat = re.compile(rf"(?<!\w){re.escape(kw)}(?!\w)", re.IGNORECASE)
            if kw_pat.search(primary):
                scores[move_id] += weight * 2
                matched[move_id].append(kw)
            elif secondary and kw_pat.search(secondary):
                scores[move_id] += weight
                matched[move_id].append(f"ctx:{kw}")

    best_id = max(scores, key=lambda mid: scores[mid])
    if scores[best_id] == 0:
        fallback = lens_profile["default_movement"]
        return MOVEMENT_PROFILES[fallback], [f"lens-default:{fallback}"]
    return MOVEMENT_PROFILES[best_id], matched[best_id]


def extract_lighting_physics(lighting_vi: str, note_vi: str, zero_bling: bool) -> dict:
    """Extract motivated lighting direction, quality, and Kelvin from Vietnamese cues."""
    combined = f"{lighting_vi} {note_vi}".strip()
    norm = normalize_for_scan(combined)

    direction = "set-left"
    if any(k in norm for k in ("ngược sáng", "phía sau", "từ sau", "backlight", "viền lưng")):
        direction = "set-back"
    elif any(k in norm for k in ("bên phải", "từ phải", "phải sang")):
        direction = "set-right"
    elif any(k in norm for k in ("trên xuống", "đèn trần", "overhead", "từ trên")):
        direction = "overhead"
    elif any(k in norm for k in ("trước mặt", "chính diện", "key trước")):
        direction = "set-front"
    elif any(k in norm for k in ("bên trái", "từ trái", "trái sang", "cửa sổ")):
        direction = "set-left"

    quality = "hard" if any(k in norm for k in ("nắng gắt", "sắc nét", "bóng cứng", "ánh sáng cứng", "xiên mạnh")) else "soft"

    kelvin_match = re.search(r"\b(\d{4})\s*k\b", combined, re.IGNORECASE)
    if kelvin_match:
        kelvin = int(kelvin_match.group(1))
    elif any(k in norm for k in ("ấm", "vàng ấm", "hoàng hôn", "đèn bếp", "3200")):
        kelvin = 3400
    elif any(k in norm for k in ("nắng sớm", "buổi sáng", "4500")):
        kelvin = 4500
    elif any(k in norm for k in ("phòng khám", "y tế", "trắng trung tính", "studio sáng")):
        kelvin = 5400
    else:
        kelvin = 5000

    source_vi = lighting_vi.strip() if lighting_vi.strip() else "ánh sáng tự nhiên qua cửa sổ lớn"
    source_en = (
        "motivated natural window daylight"
        if "cửa sổ" in norm or not lighting_vi.strip()
        else "motivated practical studio/interior key light"
    )
    if zero_bling:
        # AVPM 0% Bling: neutralize harsh glare/flashy rim cues
        quality = "soft"
        if direction == "set-back":
            source_en = "clean matte ambient daylight with gentle separation and neutral optics"

    return {
        "source_vi": source_vi,
        "source_en": source_en,
        "direction": direction,
        "direction_vi": LIGHT_DIRECTION_MAP[direction][0],
        "direction_en": LIGHT_DIRECTION_MAP[direction][1],
        "quality": quality,
        "quality_vi": LIGHT_QUALITY_MAP[quality][0],
        "quality_en": LIGHT_QUALITY_MAP[quality][1],
        "kelvin": kelvin,
    }


def render_shot_prompt(
    *,
    shot_id: str,
    aspect: str,
    engine: str,
    lang: str,
    duration_seconds: float,
    generate_seconds: int,
    lens: dict,
    movement: dict,
    lighting: dict,
    subject_vi: str,
    setting_vi: str,
    action_vi: str,
    director_note_clean: str,
    product_role_vi: str,
    sku_gate: dict,
    zero_bling: bool,
    axis: dict | None,
) -> str:
    """Assemble deterministic bilingual cinematography prompt for a specific aspect & engine."""
    frame_meta = FRAMES[aspect]
    engine_meta = ENGINE_CONTRACTS[engine]

    if lang == "vi":
        optical = lens["optical_vi"]
        if zero_bling and lens["id"] == "40mm-anamorphic":
            optical += " Giữ thấu kính sạch 0% loá sáng, tuyệt đối không tạo vệt quang học giả."
        lines = [
            f"[{shot_id} · {aspect} · {lens['label']} · {engine_meta['display_name']}]",
            f"ỐNG KÍNH VẬT LÝ: {optical}",
            f"CHUYỂN ĐỘNG MÁY: {movement['physics_vi']}",
            (
                f"ÁNH SÁNG VẬT LÝ: Nguồn chính {lighting['source_vi']} {lighting['direction_vi']}, "
                f"{lighting['quality_vi']}, nhiệt độ màu {lighting['kelvin']}K; giữ hướng bóng đổ và phản xạ "
                "đồng nhất theo vật liệu thực tế."
            ),
            f"BỐ CỤC KHUNG HÌNH: {frame_meta['composition_vi']}",
        ]
        scene_bits = [bit for bit in (setting_vi, subject_vi, action_vi) if bit]
        if scene_bits:
            lines.append("BỐI CẢNH & HÀNH ĐỘNG: " + " — ".join(scene_bits) + ".")
        if director_note_clean:
            lines.append(f"Ý ĐỒ ĐẠO DIỄN: {director_note_clean}.")
        if sku_gate["packaging_allowed"]:
            role = f" Vai trò sản phẩm: {product_role_vi}." if product_role_vi else ""
            lines.append(f"KHÓA SKU THẬT: {SKU_ATTACHED_PROMPT_VI}{role}")
        else:
            lines.append(f"KHÓA BỀ MẶT SẠCH: {CLEAN_TABLE_PROMPT_VI}")
        if zero_bling:
            lines.append(
                "CHUẨN AVPM (0% HIỆU ỨNG PHÔ TRƯƠNG): Ánh sáng tự nhiên trung thực, bề mặt mộc sạch, "
                "sắc da chân thực, tuyệt đối không hiệu ứng phô trương hay loá giả."
            )
        if axis is not None:
            if axis["side"] == "on-axis":
                lines.append(f"TRỤC 180° ({axis['id']}): Đặt máy trên trục trung tính để làm cầu nối chuyển phía.")
            else:
                ax_txt = f"TRỤC 180° ({axis['id']}): Giữ máy phía {axis['side']}"
                if axis.get("screen_direction"):
                    ax_txt += f", hướng màn hình {'trái → phải' if axis['screen_direction'] == 'ltr' else 'phải → trái'}"
                if axis.get("cross_to"):
                    ax_txt += f", di chuyển liên tục vượt trục sang phía {axis['cross_to']}"
                lines.append(ax_txt + ".")
        lines.append(
            f"NHỊP & CÔNG CỤ: Thời lượng dựng {duration_seconds:g}s (tạo clip {generate_seconds}s). {engine_meta['note_vi']}"
        )
        return "\n".join(lines)

    # English cinematography translation
    optical_en = lens["optical_en"]
    if zero_bling and lens["id"] == "40mm-anamorphic":
        optical_en += " Maintain clean neutral coatings with zero optical streaking."
    lines_en = [
        f"[{shot_id} · {aspect} · {lens['label']} · {engine_meta['display_name']}]",
        f"OPTICS: {optical_en}",
        f"CAMERA MOVEMENT PHYSICS: {movement['physics_en']}",
        (
            f"MOTIVATED LIGHTING: {lighting['source_en']} {lighting['direction_en']}, "
            f"{lighting['quality_en']}, {lighting['kelvin']}K; maintain physically consistent shadow direction, "
            "inverse-square falloff and surface reflections."
        ),
        f"FRAMING: {frame_meta['composition_en']}",
    ]
    if sku_gate["packaging_allowed"]:
        lines_en.append(f"SKU LOCK: {SKU_ATTACHED_PROMPT_EN}")
    else:
        lines_en.append(f"CLEAN TABLETOP LOCK: {CLEAN_TABLE_PROMPT_EN}")
    if zero_bling:
        lines_en.append(
            "AVPM CLEAN EDITORIAL STANDARD (0% flashy effects): truthful natural daylight, clean matte surfaces, "
            "authentic natural skin tones, zero artificial optical embellishments."
        )
    if axis is not None:
        if axis["side"] == "on-axis":
            lines_en.append(f"180-DEGREE AXIS ({axis['id']}): Neutral on-axis bridge position.")
        else:
            ax_en = f"180-DEGREE AXIS ({axis['id']}): Hold camera on side {axis['side']}"
            if axis.get("screen_direction"):
                ax_en += f", screen direction {'left-to-right' if axis['screen_direction'] == 'ltr' else 'right-to-left'}"
            if axis.get("cross_to"):
                ax_en += f", visibly cross the line in-shot to finish on side {axis['cross_to']}"
            lines_en.append(ax_en + ".")
    lines_en.append(
        f"TIMING & ENGINE: Edit duration {duration_seconds:g}s (generate {generate_seconds}s). {engine_meta['note_en']}"
    )
    return "\n".join(lines_en)


def build_negative_prompt(packaging_allowed: bool, zero_bling: bool) -> dict[str, str]:
    vi_parts = [
        "không biến dạng giải phẫu",
        "không méo hình ống kính",
        "không nhấp nháy khung hình",
        "không chữ tự sinh",
    ]
    en_parts = [
        "no anatomical distortion",
        "no warping",
        "no frame flicker",
        "no generated text",
    ]
    if not packaging_allowed:
        vi_parts.insert(0, "không hộp, chai, lọ, hũ, tuýp, gói sản phẩm, bao bì, tem nhãn hay logo tự sinh trên bàn")
        en_parts.insert(0, "no boxes, bottles, jars, tubes, sachets, commercial packaging, labels or logos on tabletop")
    else:
        vi_parts.insert(0, "không đổi hình dáng, màu sắc, số lượng hay chữ in ngoài tệp SP_*_CUTOUT.png đính kèm")
        en_parts.insert(0, "no altered packaging shape, colour, quantity or invented text beyond attached SP_*_CUTOUT.png")
    if zero_bling:
        vi_parts.append("0% Bling, không hạt lấp lánh, không kim tuyến, không bụi vàng, không ngôi sao, không lens flare")
        en_parts.append("0% Bling, no glitter, no sparkles, no shimmer, no gold dust, no starbursts, no lens flares")
    return {"vi": ", ".join(vi_parts), "en": ", ".join(en_parts)}


def validate_axis_continuity(shots_audit: list[dict]) -> dict:
    """Audit 180-degree axis rules across sequential shots within each scene."""
    sides: dict[tuple[str, str], str] = {}
    directions: dict[tuple[str, str], str] = {}
    bridge: tuple[str, str] | None = None
    violations: list[str] = []

    for shot in shots_audit:
        axis = shot["axis"]
        if axis is None:
            bridge = None
            continue
        key = (shot["scene"], axis["id"])
        side = axis["side"]
        screen = axis.get("screen_direction")
        if side == "on-axis":
            bridge = key
            continue
        if key in sides and side != sides[key] and bridge != key:
            violations.append(
                f"{shot['id']}: cắt vượt trục 180° tại '{axis['id']}' ({sides[key]} → {side}) không có cầu nối on-axis"
            )
        if axis.get("cross_to") and not shot["movement_can_cross_axis"]:
            violations.append(
                f"{shot['id']}: khai báo cross_to='{axis['cross_to']}' nhưng chuyển động '{shot['movement_id']}' không thể vượt trục"
            )
        if screen is not None:
            canonical = screen if side == "A" else ("rtl" if screen == "ltr" else "ltr")
            if key in directions and canonical != directions[key]:
                violations.append(f"{shot['id']}: screen_direction đảo ngược sai ở trục '{axis['id']}'")
            directions[key] = canonical
        sides[key] = axis.get("cross_to") or side
        bridge = None

    return {"valid": len(violations) == 0, "violations": violations}


def translate_director_notes(
    document: dict,
    *,
    engine: str = "flow",
    base_dir: Path | None = None,
    aspect_override: str | None = None,
    strict_sku: bool = False,
    strict_safe_zone: bool = False,
) -> dict:
    """Main V18 translator pipeline: Vietnamese director notes -> physical camera/lens manifest."""
    if engine not in ENGINES:
        raise ValueError(f"--engine phải là một trong: {', '.join(ENGINES)}")
    if not isinstance(document, dict):
        raise ValueError("JSON đầu vào phải là một JSON object.")

    base = (base_dir or Path.cwd()).resolve()
    project = document.get("project", {})
    if not isinstance(project, dict):
        raise ValueError("Trường 'project' phải là JSON object.")

    brand = str(project.get("brand", document.get("brand", "FullStudio"))).strip()
    title_vi = str(project.get("title_vi", document.get("title_vi", "kịch bản cảnh quay"))).strip()
    date_yymmdd = str(project.get("date_yymmdd", document.get("date_yymmdd", "261129"))).strip()
    aspect = aspect_override or str(project.get("aspect", document.get("aspect", "both"))).strip()
    if aspect not in ASPECT_CHOICES:
        raise ValueError(f"aspect phải là một trong: {', '.join(ASPECT_CHOICES)}")

    zero_bling = is_avpm_brand(brand)
    delivery_filenames = build_delivery_filenames(brand, title_vi, date_yymmdd, aspect=aspect)

    raw_shots = document.get("shots")
    if not isinstance(raw_shots, list) or not raw_shots:
        raise ValueError("Trường 'shots' phải là danh sách khác rỗng.")

    aspects = ("9:16", "16:9") if aspect == "both" else (aspect,)
    seen_ids: set[str] = set()
    translated_by_aspect: dict[str, list[dict]] = {FRAMES[a]["delivery_key"]: [] for a in aspects}
    axis_audit_rows: list[dict] = []
    wide_ids: list[str] = []
    safe_zone_violations: list[dict] = []
    all_scrubbed_bling: list[str] = []
    clean_table_shots: list[str] = []
    sku_locked_shots: list[str] = []

    for idx, raw in enumerate(raw_shots):
        where = f"shots[{idx}]"
        if not isinstance(raw, dict):
            raise ValueError(f"{where}: mỗi cú máy phải là JSON object.")
        shot_id = str(raw.get("id", f"S{idx + 1:02d}")).strip()
        if not IDENTIFIER_RE.fullmatch(shot_id):
            raise ValueError(f"{where}.id: '{shot_id}' phải chỉ gồm chữ ASCII, số, _ hoặc -")
        if shot_id in seen_ids:
            raise ValueError(f"{where}.id: ID cú máy bị trùng '{shot_id}'")
        seen_ids.add(shot_id)

        scene = str(raw.get("scene", "scene_01")).strip()
        if not IDENTIFIER_RE.fullmatch(scene):
            raise ValueError(f"{where}.scene: '{scene}' không hợp lệ")

        duration = raw.get("duration_seconds", 3.0)
        if type(duration) not in (int, float) or not (1.0 <= float(duration) <= 15.0):
            raise ValueError(f"{where}.duration_seconds: phải là số từ 1 đến 15 giây")
        duration = float(duration)

        note_vi = str(raw.get("director_note_vi", raw.get("note", ""))).strip()
        if not note_vi:
            raise ValueError(f"{where}: cần ghi chú đạo diễn tiếng Việt ('director_note_vi' hoặc 'note')")

        subject_vi = str(raw.get("subject_vi", "")).strip()
        setting_vi = str(raw.get("setting_vi", "")).strip()
        action_vi = str(raw.get("action_vi", "")).strip()
        lighting_vi = str(raw.get("lighting_vi", "")).strip()
        product_role_vi = str(raw.get("product_role_vi", "")).strip()

        # Resolve refs + SKU_REF (support both shot.sku_ref and shot.refs.SKU_REF)
        raw_refs = raw.get("refs") or {}
        if not isinstance(raw_refs, dict):
            raise ValueError(f"{where}.refs: phải là JSON object")
        sku_ref_raw = raw.get("sku_ref")
        if sku_ref_raw is None and "SKU_REF" in raw_refs:
            sku_ref_raw = raw_refs["SKU_REF"]
        for k in raw_refs:
            if k.upper() == "SKU_REF" and k != "SKU_REF":
                raise ValueError(f"{where}.refs: dùng đúng khóa chuẩn 'SKU_REF'")

        sku_gate = validate_sp_cutout_sku(sku_ref_raw, base)
        if strict_sku and sku_ref_raw is not None and not sku_gate["packaging_allowed"]:
            raise ValueError(f"{shot_id}: {sku_gate['reason']}")

        # Check ingredient count limit for Google Flow (max 3 @mention Ingredients)
        effective_refs: dict[str, str] = {}
        for ref_k, ref_v in raw_refs.items():
            if ref_k == "SKU_REF":
                continue
            effective_refs[ref_k] = str((base / str(ref_v)).resolve())
        if sku_gate["packaging_allowed"]:
            effective_refs["SKU_REF"] = sku_gate["path"]
            sku_locked_shots.append(shot_id)
        else:
            clean_table_shots.append(shot_id)

        max_ing = ENGINE_CONTRACTS[engine]["max_reference_ingredients"]
        if len(effective_refs) > max_ing:
            raise ValueError(
                f"{shot_id}: vượt giới hạn {max_ing} ảnh tham chiếu (Ingredients) của engine '{engine}' "
                f"(đang có {len(effective_refs)})"
            )

        # Lens & Movement translation (run before scrubbing so cues remain intact, while AVPM bling scrubbed cleanly)
        context_vi = " ".join(part for part in (setting_vi, action_vi, subject_vi) if part)
        lens_profile, lens_triggers = translate_lens(note_vi, context_vi, raw.get("lens_override"))
        movement_profile, movement_triggers = translate_movement(
            note_vi, context_vi, lens_profile, raw.get("movement_override")
        )
        if lens_profile["recommended_size"] in ("WS", "MLS"):
            wide_ids.append(shot_id)

        # Sanitize packaging references if NO valid SKU_REF
        sanitized_pkg_hits: list[str] = []
        note_clean, setting_clean, action_clean, subject_clean, lighting_clean = (
            note_vi, setting_vi, action_vi, subject_vi, lighting_vi
        )
        if not sku_gate["packaging_allowed"]:
            checked_fields = [note_clean, setting_clean, action_clean, subject_clean, lighting_clean]
            all_pkg = sorted({h for txt in checked_fields for h in packaging_hits(txt)})
            if all_pkg and strict_sku:
                raise ValueError(
                    f"{shot_id}: phát hiện từ vựng bao bì {all_pkg} khi không có SKU_REF hợp lệ (SP_*_CUTOUT.png)"
                )
            note_clean, h1 = scrub_pattern_terms(note_clean, PACKAGING_RE)
            setting_clean, h2 = scrub_pattern_terms(setting_clean, PACKAGING_RE)
            action_clean, h3 = scrub_pattern_terms(action_clean, PACKAGING_RE)
            subject_clean, h4 = scrub_pattern_terms(subject_clean, PACKAGING_RE)
            lighting_clean, h5 = scrub_pattern_terms(lighting_clean, PACKAGING_RE)
            sanitized_pkg_hits = sorted(set(all_pkg + h1 + h2 + h3 + h4 + h5))
        sku_gate = dict(sku_gate, sanitized_packaging_hits=sanitized_pkg_hits)

        # AVPM 0% Bling Enforcement
        scrubbed_bling: list[str] = []
        if zero_bling:
            note_clean, b1 = scrub_pattern_terms(note_clean, BLING_RE)
            setting_clean, b2 = scrub_pattern_terms(setting_clean, BLING_RE)
            action_clean, b3 = scrub_pattern_terms(action_clean, BLING_RE)
            subject_clean, b4 = scrub_pattern_terms(subject_clean, BLING_RE)
            lighting_clean, b5 = scrub_pattern_terms(lighting_clean, BLING_RE)
            product_role_vi, b6 = scrub_pattern_terms(product_role_vi, BLING_RE)
            scrubbed_bling = sorted(set(b1 + b2 + b3 + b4 + b5 + b6))
            all_scrubbed_bling.extend(scrubbed_bling)

        lighting = extract_lighting_physics(lighting_clean, note_clean, zero_bling=zero_bling)

        # Validate 180-degree axis if supplied
        axis = raw.get("axis")
        if axis is not None:
            if not isinstance(axis, dict) or "id" not in axis or "side" not in axis:
                raise ValueError(f"{where}.axis: cần 'id' và 'side' (A / B / on-axis)")
            if axis["side"] not in ("A", "B", "on-axis"):
                raise ValueError(f"{where}.axis.side: chọn A / B / on-axis")
            if axis.get("screen_direction") not in (None, "ltr", "rtl"):
                raise ValueError(f"{where}.axis.screen_direction: chọn ltr / rtl")
            if axis.get("cross_to") not in (None, "A", "B"):
                raise ValueError(f"{where}.axis.cross_to: chọn A / B")

        axis_audit_rows.append({
            "id": shot_id,
            "scene": scene,
            "axis": axis,
            "movement_id": movement_profile["id"],
            "movement_can_cross_axis": movement_profile["can_cross_axis"],
        })

        # Validate any overlay_regions_9x16 against 5 forbidden black zones
        overlay_checks: list[dict] = []
        for reg in raw.get("overlay_regions_9x16", []):
            check = validate_overlay_rect_9x16(reg["x"], reg["y"], reg["width"], reg["height"])
            check["label"] = reg.get("label", "overlay")
            overlay_checks.append(check)
            if not check["valid"]:
                safe_zone_violations.append({"shot_id": shot_id, **check})
                if strict_safe_zone:
                    raise ValueError(
                        f"{shot_id}: vùng overlay '{check['label']}' chạm Vùng Đen Cấm 9:16: {check['violations']}"
                    )

        gen_sec = calc_optimal_generate_seconds(duration, engine)
        neg_prompt = build_negative_prompt(sku_gate["packaging_allowed"], zero_bling)

        for ratio in aspects:
            delivery_key = FRAMES[ratio]["delivery_key"]
            prompts = {}
            for lang in ("vi", "en"):
                prompt_text = render_shot_prompt(
                    shot_id=shot_id,
                    aspect=ratio,
                    engine=engine,
                    lang=lang,
                    duration_seconds=duration,
                    generate_seconds=gen_sec,
                    lens=lens_profile,
                    movement=movement_profile,
                    lighting=lighting,
                    subject_vi=subject_clean,
                    setting_vi=setting_clean,
                    action_vi=action_clean,
                    director_note_clean=note_clean,
                    product_role_vi=product_role_vi,
                    sku_gate=sku_gate,
                    zero_bling=zero_bling,
                    axis=axis,
                )
                # Final mathematical guardrails on positive prompts
                if not sku_gate["packaging_allowed"]:
                    leaks = packaging_hits(prompt_text)
                    if leaks:
                        raise RuntimeError(f"{shot_id} ({ratio}/{lang}): rò rỉ từ vựng bao bì {leaks} khi khóa bàn trống")
                if zero_bling:
                    bleaks = bling_hits(prompt_text)
                    if bleaks:
                        raise RuntimeError(f"{shot_id} ({ratio}/{lang}): vi phạm 0% Bling cho AVPM ({bleaks})")
                prompts[lang] = prompt_text

            shot_out = {
                "id": shot_id,
                "scene": scene,
                "recommended_shot_size": lens_profile["recommended_size"],
                "duration_seconds": duration,
                "generate_seconds": gen_sec,
                "camera_lens": {
                    "profile_id": lens_profile["id"],
                    "label": lens_profile["label"],
                    "focal_length_mm": lens_profile["focal_length_mm"],
                    "aperture": lens_profile["aperture"],
                    "sensor": lens_profile["sensor"],
                    "horizontal_fov_deg": lens_profile["horizontal_fov_deg"],
                    "depth_of_field": lens_profile["depth_of_field"],
                    "matched_cues": lens_triggers,
                },
                "camera_movement": {
                    "profile_id": movement_profile["id"],
                    "label_vi": movement_profile["label_vi"],
                    "label_en": movement_profile["label_en"],
                    "rig_type": movement_profile["rig_type"],
                    "velocity_mps": movement_profile["velocity_mps"],
                    "inertia_curve": movement_profile["inertia_curve"],
                    "parallax_strength": movement_profile["parallax_strength"],
                    "matched_cues": movement_triggers,
                },
                "lighting_physics": lighting,
                "sku_gate": sku_gate,
                "requires_sku_attachment": sku_gate["packaging_allowed"],
                "refs": copy.deepcopy(effective_refs),
                "brand_guard": {
                    "brand": brand,
                    "zero_bling_enforced": zero_bling,
                    "scrubbed_bling_terms": scrubbed_bling,
                },
                "axis": axis,
                "prompts": prompts,
                "negative_prompt": neg_prompt,
            }
            if ratio == "9:16":
                shot_out["overlay_safe_zone"] = VERTICAL_9X16_SAFE_ZONE["universal_safe_rect"]
                if overlay_checks:
                    shot_out["overlay_region_checks"] = overlay_checks
            translated_by_aspect[delivery_key].append(shot_out)

    axis_audit = validate_axis_continuity(axis_audit_rows)
    total = len(raw_shots)
    wide_pct = round(100.0 * len(wide_ids) / total, 2)

    deliveries: dict[str, dict] = {}
    for ratio in aspects:
        key = FRAMES[ratio]["delivery_key"]
        info = delivery_filenames[key]
        entry = {
            **info,
            "engine_mode": ENGINE_CONTRACTS[engine]["video_mode"],
            "shots": translated_by_aspect[key],
        }
        if ratio == "9:16":
            entry["overlay_safe_zone"] = VERTICAL_9X16_SAFE_ZONE
        deliveries[key] = entry

    return {
        "version": VERSION,
        "engine": engine,
        "engine_contract": ENGINE_CONTRACTS[engine],
        "project": {
            "brand": brand,
            "title_vi": title_vi,
            "date_yymmdd": date_yymmdd,
            "aspect": aspect,
            "zero_bling_enforced": zero_bling,
        },
        "deliveries": deliveries,
        "audits": {
            "total_shots": total,
            "wide_shots": wide_ids,
            "wide_ratio_pct": wide_pct,
            "wide_cadence_25_35_ok": 25.0 <= wide_pct <= 35.0,
            "clean_table_locked_shots": clean_table_shots,
            "sku_locked_shots": sku_locked_shots,
            "avpm_zero_bling_active": zero_bling,
            "avpm_scrubbed_bling_terms": sorted(set(all_scrubbed_bling)),
            "axis_180_continuity": axis_audit,
            "safe_zone_9x16_violations": safe_zone_violations,
        },
    }


def _unique_object_hook(pairs: list[tuple[str, object]]) -> dict:
    result: dict = {}
    for k, v in pairs:
        if k in result:
            raise ValueError(f"JSON có khóa trùng lặp: '{k}'")
        result[k] = v
    return result


def translate_file(
    notes_path: Path,
    *,
    engine: str,
    out_path: Path | None,
    aspect: str | None = None,
    strict_sku: bool = False,
    strict_safe_zone: bool = False,
) -> dict:
    source = notes_path.resolve()
    if not source.is_file():
        raise ValueError(f"Không tìm thấy tệp --director-notes-json: {source}")
    target = out_path.resolve() if out_path is not None else None
    if target is not None:
        if target == source:
            raise ValueError("--out-prompts-json phải khác --director-notes-json")
        if not target.parent.is_dir():
            raise ValueError(f"Thư mục cha của --out-prompts-json chưa tồn tại: {target.parent}")

    text = source.read_text(encoding="utf-8").removeprefix("\ufeff")
    document = json.loads(text, object_pairs_hook=_unique_object_hook)
    manifest = translate_director_notes(
        document,
        engine=engine,
        base_dir=source.parent,
        aspect_override=aspect,
        strict_sku=strict_sku,
        strict_safe_zone=strict_safe_zone,
    )

    if target is not None:
        for delivery in manifest["deliveries"].values():
            for shot in delivery["shots"]:
                for ref_path in shot["refs"].values():
                    if target == Path(ref_path).resolve():
                        raise ValueError("--out-prompts-json không được ghi đè ảnh tham chiếu SKU_REF")
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as fh:
                tmp_path = Path(fh.name)
                json.dump(manifest, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            tmp_path.replace(target)
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "V18 Camera Lens & Movement Physics Translator — dịch ghi chú đạo diễn tiếng Việt sang "
            "thông số ống kính & chuyển động máy vật lý cho Gemini Web Pro, Google Flow và OpenAI Sora."
        )
    )
    parser.add_argument("--director-notes-json", type=Path, help="Tệp JSON UTF-8 chứa ghi chú đạo diễn tiếng Việt")
    parser.add_argument("--engine", choices=ENGINES, default="flow", help="Đích tạo video (gemini-pro | flow | sora)")
    parser.add_argument("--out-prompts-json", type=Path, help="Đường dẫn xuất manifest prompt JSON UTF-8")
    parser.add_argument("--aspect", choices=ASPECT_CHOICES, default=None, help="Ghi đè tỷ lệ xuất (both | 9:16 | 16:9)")
    parser.add_argument("--strict-sku", action="store_true", help="Báo lỗi mã 2 nếu phát hiện bao bì không có SP_*_CUTOUT.png")
    parser.add_argument("--strict-safe-zone", action="store_true", help="Báo lỗi mã 2 nếu overlay chạm 5 Vùng Đen Cấm 9:16")
    parser.add_argument("--self-test", action="store_true", help="Chạy bộ 18 ca kiểm thử V18 tích hợp")
    args = parser.parse_args(argv)

    if args.self_test:
        if args.director_notes_json is not None or args.out_prompts_json is not None:
            parser.error("--self-test chạy độc lập, không truyền kèm tệp vào/ra")
        return run_self_tests()

    if args.director_notes_json is None:
        parser.error("Cần truyền --director-notes-json (hoặc dùng --self-test)")

    try:
        manifest = translate_file(
            args.director_notes_json,
            engine=args.engine,
            out_path=args.out_prompts_json,
            aspect=args.aspect,
            strict_sku=args.strict_sku,
            strict_safe_zone=args.strict_safe_zone,
        )
    except (ValueError, OSError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"LỖI DỊCH VẬT LÝ CAMERA V18: {exc}", file=sys.stderr)
        return 2

    if args.out_prompts_json is not None:
        print(
            f"OK V18 · {manifest['audits']['total_shots']} cú · engine={manifest['engine']} · "
            f"bàn trống={len(manifest['audits']['clean_table_locked_shots'])} · "
            f"SKU={len(manifest['audits']['sku_locked_shots'])} · {args.out_prompts_json}"
        )
    else:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


def _build_minimal_png(*, width: int = 4, height: int = 4, rgba: bool = True) -> bytes:
    """Create a genuine spec-compliant PNG image (RGBA or opaque RGB) using Python stdlib only."""
    color_type = 6 if rgba else 2
    pixel = b"\xd8\x9b\x42\xff" if rgba else b"\xd8\x9b\x42"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    raw = b"".join(b"\x00" + pixel * width for _ in range(height))
    idat = zlib.compress(raw)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class V18CameraPhysicsTranslatorTests(unittest.TestCase):
    def setUp(self):
        skill_dir = Path(__file__).resolve().parents[1]
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory(dir=skill_dir, prefix=".v18-selftest-")))
        self.valid_sku = self.tmp / "SP_LT_PLUS_CUTOUT.png"
        self.valid_sku.write_bytes(_build_minimal_png(width=8, height=8, rgba=True))
        self.opaque_sku = self.tmp / "SP_OPAQUE_CUTOUT.png"
        self.opaque_sku.write_bytes(_build_minimal_png(width=8, height=8, rgba=False))
        self.bad_name_sku = self.tmp / "lt_plus.png"
        self.bad_name_sku.write_bytes(_build_minimal_png(width=8, height=8, rgba=True))
        self.corrupt_sku = self.tmp / "SP_CORRUPT_CUTOUT.png"
        self.corrupt_sku.write_text("không phải tệp png", encoding="utf-8")

    def _base_doc(self, shots: list[dict], *, brand: str = "HTPM", title_vi: str = "5 sản phẩm tuổi 25",
                  date_yymmdd: str = "261129", aspect: str = "both") -> dict:
        return {
            "project": {"brand": brand, "title_vi": title_vi, "date_yymmdd": date_yymmdd, "aspect": aspect},
            "shots": shots,
        }

    def test_01_translate_24mm_wide_steadicam(self):
        doc = self._base_doc([{
            "id": "S01",
            "director_note_vi": "Toàn cảnh góc rộng 24mm đi steadicam theo dược sĩ bước vào phòng tư vấn hiện đại",
            "lighting_vi": "Cửa sổ lớn bên trái ánh sáng mềm 5200K",
        }])
        m = translate_director_notes(doc, engine="flow", base_dir=self.tmp)
        shot = m["deliveries"]["9:16"]["shots"][0]
        self.assertEqual(shot["camera_lens"]["label"], "24mm Wide Steadicam")
        self.assertEqual(shot["camera_lens"]["focal_length_mm"], 24)
        self.assertEqual(shot["camera_lens"]["aperture"], "f/2.8")
        self.assertEqual(shot["camera_movement"]["profile_id"], "steadicam-glide")
        self.assertIn("24mm Wide Steadicam", shot["prompts"]["vi"])
        self.assertIn("24mm Wide Steadicam", shot["prompts"]["en"])

    def test_02_translate_85mm_creamy_portrait(self):
        doc = self._base_doc([{
            "id": "S02",
            "director_note_vi": "Cận mặt chân dung dược sĩ mỉm cười, xóa phông mịn nền, đẩy máy vào nhẹ nhấn ánh mắt",
        }])
        m = translate_director_notes(doc, engine="gemini-pro", base_dir=self.tmp)
        shot = m["deliveries"]["9:16"]["shots"][0]
        self.assertEqual(shot["camera_lens"]["label"], "85mm f/1.8 Creamy Portrait")
        self.assertEqual(shot["camera_lens"]["focal_length_mm"], 85)
        self.assertEqual(shot["camera_lens"]["aperture"], "f/1.8")
        self.assertEqual(shot["camera_movement"]["profile_id"], "slow-dolly-in")
        self.assertIn("85mm f/1.8 Creamy Portrait", shot["prompts"]["vi"])
        self.assertIn("creamy circular bokeh", shot["prompts"]["en"])

    def test_03_translate_100mm_macro_probe(self):
        doc = self._base_doc([{
            "id": "S03",
            "director_note_vi": "Siêu cận đặc tả giọt serum trên mặt kính, luồn sát bề mặt bằng ống probe",
        }])
        m = translate_director_notes(doc, engine="sora", base_dir=self.tmp)
        shot = m["deliveries"]["Ngang\\16:9"]["shots"][0]
        self.assertEqual(shot["camera_lens"]["label"], "100mm Macro Probe")
        self.assertEqual(shot["camera_lens"]["focal_length_mm"], 100)
        self.assertEqual(shot["camera_movement"]["profile_id"], "macro-probe-push")
        self.assertIn("100mm Macro Probe", shot["prompts"]["vi"])
        self.assertIn("100mm Macro Probe", shot["prompts"]["en"])

    def test_04_translate_other_lenses_and_movements(self):
        cases = [
            ("Trung toàn đời thường cầm tay vai máy theo nhân vật", "35mm Environmental Prime", "controlled-handheld"),
            ("Trung cảnh ngồi bàn tư vấn ngang tầm mắt, khóa khung chân máy cố định", "50mm Natural Cinema Prime", "tripod-locked"),
            ("Quay anamorphic chạy cung lượn vòng quanh bàn", "40mm Anamorphic T2.0", "parallax-orbit-arc"),
            ("Cận chân dung kéo nét từ tiền cảnh vào ánh mắt", "85mm f/1.8 Creamy Portrait", "rack-focus-pull"),
            ("Trung cảnh trượt ngang slider qua bàn gỗ", "50mm Natural Cinema Prime", "lateral-truck-slider"),
            ("Đại cảnh hạ cần crane từ trên xuống mở không gian", "24mm Wide Steadicam", "crane-jib-reveal"),
            ("Trung cảnh dolly lùi chậm mở rộng dần căn phòng", "50mm Natural Cinema Prime", "slow-dolly-out"),
        ]
        for idx, (note, exp_lens, exp_move) in enumerate(cases, start=1):
            with self.subTest(note=note):
                m = translate_director_notes(
                    self._base_doc([{"id": f"M{idx}", "director_note_vi": note}]),
                    engine="flow",
                    base_dir=self.tmp,
                )
                shot = m["deliveries"]["9:16"]["shots"][0]
                self.assertEqual(shot["camera_lens"]["label"], exp_lens)
                self.assertEqual(shot["camera_movement"]["profile_id"], exp_move)

    def test_05_auto_lock_clean_table_when_no_sku_ref(self):
        doc = self._base_doc([{
            "id": "S01",
            "director_note_vi": "Trung cảnh 50mm chuyên gia ngồi bàn gỗ tư vấn chăm sóc da",
            "sku_ref": None,
        }])
        m = translate_director_notes(doc, engine="flow", base_dir=self.tmp)
        shot = m["deliveries"]["9:16"]["shots"][0]
        self.assertFalse(shot["requires_sku_attachment"])
        self.assertTrue(shot["sku_gate"]["clean_table_locked"])
        self.assertEqual(shot["sku_gate"]["clean_table_lock_phrase"], "mặt bàn trống gọn gàng")
        self.assertIn("mặt bàn trống gọn gàng", shot["prompts"]["vi"])
        self.assertIn("clean, uncluttered empty tabletop", shot["prompts"]["en"])
        self.assertEqual(packaging_hits(shot["prompts"]["vi"]), [])
        self.assertEqual(packaging_hits(shot["prompts"]["en"]), [])
        self.assertEqual(m["audits"]["clean_table_locked_shots"], ["S01"])

    def test_06_smuggled_packaging_without_sku_neutralized_and_strict_rejects(self):
        doc = self._base_doc([{
            "id": "S01",
            "director_note_vi": "Cận 85mm chuyên gia chỉ vào hộp sản phẩm và lọ kem đặt trên bàn",
            "setting_vi": "Trên bàn có một chai serum và bao bì trắng",
        }])
        m = translate_director_notes(doc, engine="flow", base_dir=self.tmp, strict_sku=False)
        shot = m["deliveries"]["9:16"]["shots"][0]
        self.assertTrue(shot["sku_gate"]["clean_table_locked"])
        self.assertIn("mặt bàn trống gọn gàng", shot["prompts"]["vi"])
        self.assertTrue(len(shot["sku_gate"]["sanitized_packaging_hits"]) >= 3)
        self.assertEqual(packaging_hits(shot["prompts"]["vi"]), [])
        self.assertEqual(packaging_hits(shot["prompts"]["en"]), [])
        with self.assertRaisesRegex(ValueError, "từ vựng bao bì"):
            translate_director_notes(doc, engine="flow", base_dir=self.tmp, strict_sku=True)

    def test_07_vietnamese_false_homophones_preserved(self):
        doc = self._base_doc([{
            "id": "S01",
            "director_note_vi": "Toàn cảnh phòng họp sáng, hai người phối hợp bình tĩnh giới thiệu gói khám tổng quát, không lo lắng",
        }])
        m = translate_director_notes(doc, engine="gemini-pro", base_dir=self.tmp)
        shot = m["deliveries"]["9:16"]["shots"][0]
        self.assertEqual(shot["sku_gate"]["sanitized_packaging_hits"], [])
        self.assertIn("phòng họp", shot["prompts"]["vi"])
        self.assertIn("bình tĩnh", shot["prompts"]["vi"])
        self.assertIn("gói khám", shot["prompts"]["vi"])

    def test_08_valid_sp_cutout_png_unlocks_sku_attachment(self):
        doc = self._base_doc([{
            "id": "S01",
            "director_note_vi": "Cận 85mm chuyên gia giới thiệu sản phẩm thật đặt gọn trên bàn gỗ",
            "product_role_vi": "Hộp LT Plus thật đặt bên phải bàn tư vấn",
            "sku_ref": self.valid_sku.name,
        }])
        m = translate_director_notes(doc, engine="flow", base_dir=self.tmp)
        for key in ("9:16", "Ngang\\16:9"):
            shot = m["deliveries"][key]["shots"][0]
            self.assertTrue(shot["requires_sku_attachment"])
            self.assertFalse(shot["sku_gate"]["clean_table_locked"])
            self.assertEqual(shot["sku_gate"]["status"], "accepted")
            self.assertEqual(shot["refs"]["SKU_REF"], str(self.valid_sku.resolve()))
            self.assertIn("SP_*_CUTOUT.png", shot["prompts"]["vi"])
            self.assertNotIn("mặt bàn trống gọn gàng", shot["prompts"]["vi"])
        self.assertEqual(m["audits"]["sku_locked_shots"], ["S01"])

    def test_09_invalid_sku_rejected_and_falls_back_to_clean_table(self):
        bad_refs = [
            self.bad_name_sku.name,
            self.opaque_sku.name,
            self.corrupt_sku.name,
            "SP_MISSING_CUTOUT.png",
            "https://example.invalid/SP_WEB_CUTOUT.png",
        ]
        for ref in bad_refs:
            with self.subTest(sku_ref=ref):
                doc = self._base_doc([{"id": "S01", "director_note_vi": "Trung cảnh 50mm tư vấn", "sku_ref": ref}])
                m = translate_director_notes(doc, engine="flow", base_dir=self.tmp)
                shot = m["deliveries"]["9:16"]["shots"][0]
                self.assertEqual(shot["sku_gate"]["status"], "rejected_clean_table_fallback")
                self.assertFalse(shot["requires_sku_attachment"])
                self.assertTrue(shot["sku_gate"]["clean_table_locked"])
                self.assertIn("mặt bàn trống gọn gàng", shot["prompts"]["vi"])
                self.assertEqual(shot["refs"], {})
                with self.assertRaises(ValueError):
                    translate_director_notes(doc, engine="flow", base_dir=self.tmp, strict_sku=True)

    def test_10_avpm_zero_bling_policy_enforced(self):
        for avpm_name in ("AVPM", "An Vượng Pharma"):
            with self.subTest(brand=avpm_name):
                doc = self._base_doc(
                    [{
                        "id": "S01",
                        "director_note_vi": "Cận 85mm Chị Hậu chia sẻ, thêm hiệu ứng bling lấp lánh bụi vàng và lens flare lóe sáng",
                        "lighting_vi": "Ánh sáng nắng gắt có hạt vàng kim tuyến và ngôi sao 4 cánh",
                    }],
                    brand=avpm_name,
                    title_vi="chị Hậu chia sẻ chăm sóc sức khỏe",
                )
                m = translate_director_notes(doc, engine="gemini-pro", base_dir=self.tmp)
                shot = m["deliveries"]["9:16"]["shots"][0]
                self.assertTrue(m["audits"]["avpm_zero_bling_active"])
                self.assertTrue(shot["brand_guard"]["zero_bling_enforced"])
                self.assertGreaterEqual(len(shot["brand_guard"]["scrubbed_bling_terms"]), 4)
                self.assertEqual(bling_hits(shot["prompts"]["vi"]), [])
                self.assertEqual(bling_hits(shot["prompts"]["en"]), [])
                self.assertIn("0% Bling", shot["negative_prompt"]["vi"])
                self.assertIn("0% Bling", shot["negative_prompt"]["en"])
                self.assertEqual(shot["lighting_physics"]["quality"], "soft")

    def test_11_non_avpm_brand_keeps_zero_bling_off(self):
        doc = self._base_doc(
            [{"id": "S01", "director_note_vi": "Quay 40mm anamorphic sang trọng cho salon, ánh sáng ấm"}],
            brand="Win Hair",
            title_vi="không gian salon cao cấp",
        )
        m = translate_director_notes(doc, engine="sora", base_dir=self.tmp)
        shot = m["deliveries"]["9:16"]["shots"][0]
        self.assertFalse(shot["brand_guard"]["zero_bling_enforced"])
        self.assertEqual(shot["brand_guard"]["scrubbed_bling_terms"], [])
        self.assertNotIn("0% Bling", shot["negative_prompt"]["en"])

    def test_12_five_forbidden_black_zones_9x16_validator(self):
        self.assertTrue(validate_overlay_rect_9x16(54, 250, 830, 1295)["valid"])
        self.assertTrue(validate_overlay_rect_9x16(54, 250, 830, 1295)["inside_universal_safe_box"])
        self.assertTrue(validate_overlay_rect_9x16(54, 300, 960, 400)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(54, 200, 500, 200)["valid"])       # top < 248
        self.assertFalse(validate_overlay_rect_9x16(54, 1400, 500, 200)["valid"])      # bottom > 1548
        self.assertFalse(validate_overlay_rect_9x16(20, 400, 500, 200)["valid"])       # left < 52
        self.assertFalse(validate_overlay_rect_9x16(600, 300, 440, 200)["valid"])      # right upper > 1026
        self.assertFalse(validate_overlay_rect_9x16(400, 1000, 520, 200)["valid"])     # interaction col > 886

        bad_doc = self._base_doc([{
            "id": "S01",
            "director_note_vi": "Trung cảnh 50mm ngồi bàn tư vấn",
            "overlay_regions_9x16": [{"label": "cta_right", "x": 500, "y": 1100, "width": 450, "height": 180}],
        }])
        m = translate_director_notes(bad_doc, engine="flow", base_dir=self.tmp)
        self.assertEqual(len(m["audits"]["safe_zone_9x16_violations"]), 1)
        with self.assertRaisesRegex(ValueError, "Vùng Đen Cấm"):
            translate_director_notes(bad_doc, engine="flow", base_dir=self.tmp, strict_safe_zone=True)

    def test_13_engines_gemini_pro_flow_sora_contracts_and_ingredient_cap(self):
        doc = self._base_doc([{"id": "S01", "director_note_vi": "Toàn cảnh 24mm đi steadicam", "duration_seconds": 3.5}])
        for eng, exp_mode, exp_sec in (("flow", "reference", 4), ("gemini-pro", "single-take-prompt", 5), ("sora", "continuous-beat-take", 5)):
            with self.subTest(engine=eng):
                m = translate_director_notes(doc, engine=eng, base_dir=self.tmp)
                self.assertEqual(m["deliveries"]["9:16"]["engine_mode"], exp_mode)
                self.assertEqual(m["deliveries"]["9:16"]["shots"][0]["generate_seconds"], exp_sec)
        # Flow max 3 ingredients enforcement
        too_many = self._base_doc([{
            "id": "S01",
            "director_note_vi": "Trung cảnh 50mm",
            "refs": {
                "SKU_REF": self.valid_sku.name,
                "CHAR_1": self.bad_name_sku.name,
                "CHAR_2": self.bad_name_sku.name,
                "BG_1": self.bad_name_sku.name,
            },
        }])
        with self.assertRaisesRegex(ValueError, "vượt giới hạn 3"):
            translate_director_notes(too_many, engine="flow", base_dir=self.tmp)

    def test_14_final_filename_standard_and_ngang_split(self):
        self.assertTrue(validate_final_filename("261129 HTPM 5 sản phẩm tuổi 25 final.mp4")["valid"])
        self.assertFalse(validate_final_filename("HTPM_5_SAN_PHAM_FINAL.mp4")["valid"])
        self.assertFalse(validate_final_filename("261399 HTPM ngày sai final.mp4")["valid"])
        self.assertFalse(validate_final_filename("261129 HTPM TOAN CHU HOA final.mp4")["valid"])

        doc = self._base_doc([{"id": "S01", "director_note_vi": "Toàn cảnh 24mm"}])
        m = translate_director_notes(doc, engine="flow", base_dir=self.tmp)
        self.assertEqual(m["deliveries"]["9:16"]["relative_path"], "261129 HTPM 5 sản phẩm tuổi 25 final.mp4")
        self.assertEqual(m["deliveries"]["Ngang\\16:9"]["relative_path"], "Ngang\\261129 HTPM 5 sản phẩm tuổi 25 final.mp4")

    def test_15_dual_aspect_distinct_composition_and_safe_zone_bounds(self):
        doc = self._base_doc([{"id": "S01", "director_note_vi": "Cận chân dung 85mm chuyên gia tư vấn"}])
        m = translate_director_notes(doc, engine="gemini-pro", base_dir=self.tmp)
        v = m["deliveries"]["9:16"]
        h = m["deliveries"]["Ngang\\16:9"]
        self.assertEqual((v["width"], v["height"], v["folder"]), (1080, 1920, "."))
        self.assertEqual((h["width"], h["height"], h["folder"]), (1920, 1080, "Ngang"))
        self.assertEqual(v["overlay_safe_zone"]["universal_safe_rect"], {"min_x": 54, "max_x": 884, "min_y": 250, "max_y": 1545})
        self.assertNotIn("overlay_safe_zone", h)
        self.assertNotEqual(v["shots"][0]["prompts"]["vi"], h["shots"][0]["prompts"]["vi"])
        self.assertNotEqual(v["shots"][0]["prompts"]["en"], h["shots"][0]["prompts"]["en"])

    def test_16_axis_180_continuity_and_wide_cadence_audit(self):
        good_doc = self._base_doc([
            {"id": "S01", "scene": "clinic", "director_note_vi": "Toàn cảnh 24mm phòng khám", "axis": {"id": "desk", "side": "A", "screen_direction": "ltr"}},
            {"id": "S02", "scene": "clinic", "director_note_vi": "Trung cảnh 50mm ngồi bàn", "axis": {"id": "desk", "side": "on-axis"}},
            {"id": "S03", "scene": "clinic", "director_note_vi": "Cận 85mm chân dung", "axis": {"id": "desk", "side": "B", "screen_direction": "rtl"}},
        ])
        m_good = translate_director_notes(good_doc, engine="sora", base_dir=self.tmp)
        self.assertTrue(m_good["audits"]["axis_180_continuity"]["valid"])
        self.assertTrue(m_good["audits"]["wide_cadence_25_35_ok"])
        self.assertAlmostEqual(m_good["audits"]["wide_ratio_pct"], 33.33, places=2)

        bad_doc = self._base_doc([
            {"id": "S01", "scene": "clinic", "director_note_vi": "Toàn cảnh 24mm", "axis": {"id": "desk", "side": "A", "screen_direction": "ltr"}},
            {"id": "S02", "scene": "clinic", "director_note_vi": "Cận 85mm", "axis": {"id": "desk", "side": "B", "screen_direction": "rtl"}},
        ])
        m_bad = translate_director_notes(bad_doc, engine="sora", base_dir=self.tmp)
        self.assertFalse(m_bad["audits"]["axis_180_continuity"]["valid"])
        self.assertTrue(any("vượt trục 180°" in msg for msg in m_bad["audits"]["axis_180_continuity"]["violations"]))

    def test_17_lighting_physics_kelvin_and_direction_extraction(self):
        doc = self._base_doc([
            {"id": "S01", "director_note_vi": "Đặc tả 100mm macro khói trà", "lighting_vi": "Đèn ngược sáng ấm 3200K nắng gắt sắc nét"},
            {"id": "S02", "director_note_vi": "Trung cảnh 50mm phòng khám", "lighting_vi": "Đèn từ bên phải 5600K mềm"},
        ])
        m = translate_director_notes(doc, engine="flow", base_dir=self.tmp)
        s1, s2 = m["deliveries"]["9:16"]["shots"]
        self.assertEqual((s1["lighting_physics"]["direction"], s1["lighting_physics"]["quality"], s1["lighting_physics"]["kelvin"]), ("set-back", "hard", 3200))
        self.assertEqual((s2["lighting_physics"]["direction"], s2["lighting_physics"]["quality"], s2["lighting_physics"]["kelvin"]), ("set-right", "soft", 5600))

    def test_18_cli_utf8_atomic_and_error_guards(self):
        src = self.tmp / "ghi chú đạo diễn.json"
        out = self.tmp / "manifest ống kính.json"
        payload = self._base_doc([
            {"id": "S01", "director_note_vi": "Toàn cảnh 24mm đi steadicam mở không gian"},
            {"id": "S02", "director_note_vi": "Cận 85mm chuyên gia giới thiệu sản phẩm", "sku_ref": self.valid_sku.name},
        ])
        src.write_text("\ufeff" + json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(__file__).resolve()),
             "--director-notes-json", str(src), "--engine", "flow", "--out-prompts-json", str(out)],
            cwd=self.tmp, capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["engine"], "flow")
        self.assertIn("mặt bàn trống gọn gàng", data["deliveries"]["9:16"]["shots"][0]["prompts"]["vi"])
        self.assertTrue(data["deliveries"]["9:16"]["shots"][1]["requires_sku_attachment"])

        # Refuse overwriting input or SKU image, or writing into nonexistent parent dir
        for bad_out in (src, self.valid_sku, self.tmp / "missing_dir" / "out.json"):
            bad = subprocess.run(
                [sys.executable, "-X", "utf8", str(Path(__file__).resolve()),
                 "--director-notes-json", str(src), "--engine", "flow", "--out-prompts-json", str(bad_out)],
                cwd=self.tmp, capture_output=True, encoding="utf-8", check=False,
            )
            self.assertEqual(bad.returncode, 2)

        # Reject duplicate JSON keys
        dup = self.tmp / "dup.json"
        dup.write_text('{"shots": [], "shots": []}', encoding="utf-8")
        bad_dup = subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(__file__).resolve()),
             "--director-notes-json", str(dup), "--engine", "flow"],
            cwd=self.tmp, capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(bad_dup.returncode, 2)
        self.assertIn("trùng lặp", bad_dup.stderr)


def run_self_tests() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(V18CameraPhysicsTranslatorTests)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    if result.wasSuccessful():
        print("SELF_TEST_OK")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
