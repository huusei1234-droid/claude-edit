"""V21 Golden Hour & Studio 3-Point Physical Lighting Setup Library.

Thư viện 18 sơ đồ ánh sáng vật lý điện ảnh 3 điểm & ánh sáng tự nhiên có nguồn
(Rembrandt, Butterfly High-Key, Warm Window Practicals, Golden Hour Backlight,
Book-Light Clamshell, Macro Dual Strip-Box...) biên dịch trực tiếp thành khối
khóa ánh sáng song ngữ Việt–Anh tối ưu cho Gemini Web Pro, Google Flow và Sora.

Chuẩn Full Studio V21:
  - 4 ngữ cảnh chủ thể: pharmacist, family_drama, product_macro, clinic_interior.
  - Cưỡng chế 0% Bling khi thương hiệu là AVPM / An Vượng Pharma.
  - Khóa SKU thật SP_*_CUTOUT.png (chữ ký PNG + kênh Alpha); khi thiếu/không hợp lệ
    tự động khóa "mặt bàn trống gọn gàng" (0% bao bì giả).
  - Tuân thủ 5 Vùng Đen Cấm 9:16 (1080×1920, vùng an toàn X=54..884, Y=250..1545).
  - Tách cấu hình 9:16 (gốc) và Ngang\\16:9 với tên bàn giao chuẩn
    "<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4".
"""

from __future__ import annotations

import argparse
import copy
import datetime
import json
import os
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


VERSION = "V21-golden-hour-studio-lighting-library"
SUBJECT_TYPES = ("pharmacist", "family_drama", "product_macro", "clinic_interior")
ENGINES = ("gemini-pro", "flow", "sora")
ENGINE_CLI_CHOICES = ("all", *ENGINES)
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
        "lighting_framing_vi": (
            "Khung dọc 9:16 (1080×1920): đặt vùng sáng chủ thể, mắt và điểm sáng chính gọn trong vùng an toàn "
            "X=54..884, Y=250..1545; giảm nhẹ độ sáng vùng đỉnh Y<248 và đáy Y>1548 để chữ phủ luôn nổi rõ, "
            "giữ lề phải nửa dưới (X>884 ở Y>=860) tối dịu không tranh chấp cột nút tương tác."
        ),
        "lighting_framing_en": (
            "Dedicated 9:16 vertical frame (1080x1920): keep the key-lit face, catchlights and focal highlights "
            "inside the safe rectangle X=54..884, Y=250..1545; feather exposure gently at top (Y<248) and bottom "
            "(Y>1548) and keep the lower-right column (X>884 at Y>=860) calm without bright distracting hotspots."
        ),
    },
    "16:9": {
        "width": 1920,
        "height": 1080,
        "folder": "Ngang",
        "delivery_key": "Ngang\\16:9",
        "lighting_framing_vi": (
            "Khung ngang 16:9 (1920×1080, xuất vào Ngang\\): mở rộng phân tầng sáng–tối theo chiều ngang, đặt nguồn "
            "đèn thực tế (cửa sổ hoặc đèn bàn) ở một phần ba khung bên để dẫn hướng nhìn và tạo chiều sâu phòng."
        ),
        "lighting_framing_en": (
            "Dedicated 16:9 widescreen frame (1920x1080, delivered into Ngang\\): sculpt lateral light-to-shadow "
            "falloff across the full 1920px width, anchoring motivated practicals or window spills on side thirds."
        ),
    },
}

CLEAN_TABLE_LOCK_PHRASE_VI = "mặt bàn trống gọn gàng"
CLEAN_TABLE_LOCK_VI = (
    "Khóa mặt bàn trống gọn gàng, tuyệt đối chỉ chiếu sáng nhân vật, bề mặt vật liệu tự nhiên và đạo cụ đời "
    "thường phi thương mại."
)
CLEAN_TABLE_LOCK_EN = (
    "Lock a clean, uncluttered empty tabletop; light only the natural subject, organic materials, and "
    "non-commercial everyday props."
)
SKU_ATTACHED_LOCK_VI = (
    "Khóa chặt ánh sáng phản xạ và khối bóng theo tệp ảnh tách nền SP_*_CUTOUT.png đính kèm ở khóa SKU_REF; "
    "giữ nguyên màu sắc, tỷ lệ và chữ in nhãn gốc, không làm cháy sáng hay biến dạng nhãn."
)
SKU_ATTACHED_LOCK_EN = (
    "Anchor specular sheen and surface bounce strictly to the attached SP_*_CUTOUT.png asset at SKU_REF; "
    "preserve true packaging proportions, brand colours and crisp label legibility with zero specular blowout."
)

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

BLING_RE = re.compile(
    r"\b(?:"
    r"bling|glitter|sparkl(?:e|es|ing)|shimmer(?:ing|s)?|gold dust|golden particles?|"
    r"starbursts?|lens flares?|anamorphic flares?|flares?|glints?|twinkl(?:e|es|ing)|"
    r"neon glow|glossy glow|bokeh stars?|sunbursts?|halos?|"
    r"lấp lánh|ánh kim|kim tuyến|bụi vàng|hạt sáng|hạt vàng|ngôi sao|tia sao|"
    r"lóe sáng|lóe chói|hào quang|phát sáng chói|viền neon|chói lòa|hiệu ứng bling"
    r")\b",
    re.IGNORECASE,
)

AVPM_BRAND_RE = re.compile(r"\b(?:avpm|an\s*vuong(?:\s*pharma)?|an\s*vượng(?:\s*pharma)?)\b", re.IGNORECASE)


def _setup(
    *,
    key_id: str,
    name_vi: str,
    name_en: str,
    category: str,
    contrast_ratio: str,
    key_kelvin: int,
    fill_kelvin: int,
    rim_kelvin: int,
    recommended_subjects: tuple[str, ...],
    key_vi: str,
    key_en: str,
    fill_vi: str,
    fill_en: str,
    rim_vi: str,
    rim_en: str,
    practical_vi: str,
    practical_en: str,
    falloff_vi: str,
    falloff_en: str,
    avpm_safe_vi: str,
    avpm_safe_en: str,
) -> dict:
    return {
        "id": key_id,
        "name_vi": name_vi,
        "name_en": name_en,
        "category": category,
        "contrast_ratio": contrast_ratio,
        "kelvin_map": {"key": key_kelvin, "fill": fill_kelvin, "rim": rim_kelvin},
        "recommended_subjects": list(recommended_subjects),
        "three_point": {
            "key": {"vi": key_vi, "en": key_en, "kelvin": key_kelvin},
            "fill": {"vi": fill_vi, "en": fill_en, "kelvin": fill_kelvin},
            "rim": {"vi": rim_vi, "en": rim_en, "kelvin": rim_kelvin},
        },
        "practicals": {"vi": practical_vi, "en": practical_en},
        "falloff_physics": {"vi": falloff_vi, "en": falloff_en},
        "avpm_matte_override": {"vi": avpm_safe_vi, "en": avpm_safe_en},
    }


# Thư viện chuẩn 18 Sơ đồ Ánh sáng Vật lý Điện ảnh 3 điểm & Ánh sáng Tự nhiên Có Nguồn
LIGHTING_LIBRARY: dict[str, dict] = {
    "rembrandt": _setup(
        key_id="rembrandt",
        name_vi="Rembrandt 3 điểm cổ điển (Tam giác sáng má tối 4:1)",
        name_en="Classic Rembrandt 3-Point Lighting (4:1 Sculpted Contrast)",
        category="portrait-drama",
        contrast_ratio="4:1",
        key_kelvin=4600,
        fill_kelvin=4800,
        rim_kelvin=3400,
        recommended_subjects=("family_drama", "pharmacist"),
        key_vi="Đèn chính đặt chếch 45° bên trái máy, cao hơn tầm mắt 30° qua Octabox 90cm gắn lưới tổ ong 40° (4600K), tạo khối tam giác sáng đặc trưng trên gò má bên tối.",
        key_en="Key light positioned 45° camera-left and 30° elevated through a 90cm Octabox with 40° eggcrate grid (4600K), sculpting the classic illuminated cheek triangle on the shadow side.",
        fill_vi="Tấm hắt sáng trắng/bạc thụ động bên phải giữ tỷ lệ tương phản 4:1 (-2 EV), giữ chiều sâu hốc mắt và đường viền hàm rõ khối.",
        fill_en="Passive matte white/silver V-flat bounce on camera-right maintaining a 4:1 contrast ratio (-2 EV), preserving eye socket depth and jaw structure.",
        rim_vi="Đèn tách vai ấm nhẹ (3400K, -1 EV) đặt chéo phía sau bên tối, tách mượt tóc và vai áo khỏi nền phòng trầm.",
        rim_en="Subtle warm kicker behind the shadow shoulder (3400K, -1 EV) carving clean separation between hair/shoulders and the mid-dark backdrop.",
        practical_vi="Đèn bàn chụp vải ấm (2800K) mờ hậu cảnh góc phòng làm điểm neo vật lý tự nhiên.",
        practical_en="Dim linen-shaded practical table lamp (2800K) softly defocused in the background corner as motivated spatial anchor.",
        falloff_vi="Độ suy giảm ánh sáng rõ theo định luật bình phương nghịch đảo; tường hậu cảnh tối hơn mặt chủ thể khoảng 1.5 stop.",
        falloff_en="Pronounced inverse-square falloff across the face; rear wall sits 1.5 stops darker than the key-lit cheek.",
        avpm_safe_vi="Ánh sáng Rembrandt mộc dịu, giữ bóng chuyển mượt tự nhiên, 0% loá cạnh gắt hay vệt sáng phô trương.",
        avpm_safe_en="Softly rolled-off matte Rembrandt modelling with organic skin gradients and zero harsh specular glares.",
    ),
    "butterfly-high-key": _setup(
        key_id="butterfly-high-key",
        name_vi="Butterfly High-Key sáng sạch chuẩn Beauty & Dược sĩ (1.5:1)",
        name_en="Butterfly / Paramount High-Key Studio Lighting (1.5:1 Clean Luminous)",
        category="studio-beauty",
        contrast_ratio="1.5:1",
        key_kelvin=5400,
        fill_kelvin=5400,
        rim_kelvin=5600,
        recommended_subjects=("pharmacist", "clinic_interior"),
        key_vi="Đèn chính đặt thẳng trục ống kính nâng cao +25° qua Softbox lớn 120cm tản 2 lớp (5400K, CRI ≥ 96), đổ bóng cánh bướm mảnh đều ngay dưới sống mũi và cằm.",
        key_en="Key light centered directly above the lens axis (+25° tilt) through a 120cm double-diffused softbox (5400K, CRI >= 96), casting a tight symmetrical micro-shadow directly beneath the nose.",
        fill_vi="Phản quang vỏ sò (Clamshell) dưới ngực đẩy sáng đều vùng bọng mắt và cổ ở tỷ lệ nhẹ 1.5:1 (-0.5 EV), làn da sáng mịn không mất lỗ chân lông thật.",
        fill_en="Lower curved clamshell reflector below chest height lifting under-eye and chin shadows at a gentle 1.5:1 ratio (-0.5 EV), keeping natural skin pore texture clean.",
        rim_vi="Cặp đèn viền mềm hai bên phía sau (5600K, -0.7 EV) tách gọn viền tóc và áo blouse trắng trên phông sáng sạch.",
        rim_en="Dual soft back-edge lights (5600K, -0.7 EV) cleanly separating hair contour and white lab coat against a bright neutral background.",
        practical_vi="Nền phòng tư vấn / phòng khám sáng đều (+0.3 EV) không ám màu, tạo cảm giác sạch sẽ tin cậy.",
        practical_en="Evenly illuminated high-key consultation backdrop (+0.3 EV) with neutral white balance conveying clinical trustworthiness.",
        falloff_vi="Suy giảm ánh sáng rất êm nhờ diện tích nguồn sáng lớn đặt gần, không tạo điểm cháy gắt trên trán hay gò má.",
        falloff_en="Ultra-gentle broad-source falloff preventing forehead or cheekbone specular clipping while keeping natural eye catchlights.",
        avpm_safe_vi="Tản lụa 2 lớp giữ sắc da lì mịn tự nhiên, triệt tiêu hoàn toàn điểm chói dầu và hiệu ứng lấp lánh.",
        avpm_safe_en="Double-silk diffusion ensures natural matte skin highlights with zero glossy shine or artificial shimmer.",
    ),
    "warm-window-practicals": _setup(
        key_id="warm-window-practicals",
        name_vi="Cửa sổ ánh sáng ấm + Đèn phòng thực tế (3:1 Đời thường)",
        name_en="Warm Window Daylight + Motivated Interior Practicals (3:1 Lived-In)",
        category="motivated-natural",
        contrast_ratio="3:1",
        key_kelvin=4500,
        fill_kelvin=4200,
        rim_kelvin=2700,
        recommended_subjects=("family_drama", "pharmacist"),
        key_vi="Nguồn chính là khung cửa sổ lớn bên trái phủ rèm voan mỏng đón nắng dịu 4500K, tản mềm khắp gương mặt và mặt bàn gỗ.",
        key_en="Motivated large set-left window filtered through a sheer linen curtain (4500K), wrapping soft natural daylight across faces and the wooden table.",
        fill_vi="Hắt sáng từ tường kem đối diện (4200K, tỷ lệ 3:1, -1.5 EV) kết hợp cờ đen Negative Fill phía mép khung phải để giữ chiều sâu tự nhiên.",
        fill_en="Natural warm wall bounce (4200K, 3:1 ratio, -1.5 EV) paired with camera-right black negative fill to preserve realistic room depth.",
        rim_vi="Ánh đèn cây / đèn bàn ấm 2700K đặt thực tế ở góc sâu hậu cảnh tách nhẹ vai áo bằng sắc vàng ấm gia đình.",
        rim_en="Motivated 2700K practical floor/table lamp glowing in the deep rear corner, tracing warm household rim separation onto shoulders.",
        practical_vi="Cửa sổ nhìn thấy một phần và bóng đèn dây tóc ấm tạo cặp đối vị màu ngày–ấm chân thực.",
        practical_en="Partially visible sheer window and warm tungsten practical bulb establishing authentic warm-vs-daylight depth.",
        falloff_vi="Ánh sáng cửa sổ giảm dần tự nhiên từ mép bàn gần cửa sổ vào sâu trong phòng khách/bếp.",
        falloff_en="Natural directional window falloff fading smoothly from the window-side tabletop toward the deeper interior walls.",
        avpm_safe_vi="Ánh sáng sinh hoạt đời thực mộc mạc, giữ sắc gỗ và da ấm vừa phải, không tia nắng lóe giả.",
        avpm_safe_en="Grounded everyday household light with calm matte wall bounce and zero synthetic sun streaks.",
    ),
    "golden-hour-backlight-haze": _setup(
        key_id="golden-hour-backlight-haze",
        name_vi="Giờ Vàng Ngược Sáng Dịu + Hắt Sáng Bầu Trời (3.5:1)",
        name_en="Golden Hour Low-Sun Backlight + Open-Sky Fill (3.5:1)",
        category="golden-hour",
        contrast_ratio="3.5:1",
        key_kelvin=5600,
        fill_kelvin=5800,
        rim_kelvin=3200,
        recommended_subjects=("family_drama", "product_macro", "pharmacist"),
        key_vi="Lấy ánh sáng bầu trời mát dịu 5600K hắt vào chính diện mặt qua tấm lụa trắng lớn để chủ thể không nheo mắt và giữ màu da chuẩn.",
        key_en="Expose the face cleanly using diffused open-sky front-45° bounce (5600K) so skin remains truthful and eyes stay relaxed without squinting.",
        fill_vi="Môi trường sân/nền xung quanh hắt nhẹ (5800K, 3.5:1, -1.7 EV) giữ chi tiết áo quần tự nhiên.",
        fill_en="Natural open-shade ambient bounce (5800K, 3.5:1 ratio, -1.7 EV) preserving clean shadow detail in garments.",
        rim_vi="Nắng chiều muộn hạ thấp góc 12° (3200K) từ phía sau chéo 3/4 phủ dải sáng vàng ấm mềm dọc viền tóc, vai và tán lá.",
        rim_en="Low 12° late-afternoon sun (3200K) from rear 3/4 wrapping soft warm golden edge separation around hair, shoulders and foliage.",
        practical_vi="Bối cảnh sân hiên hoặc cửa kính rộng đón nắng cuối chiều, không khí trong trẻo ấm áp.",
        practical_en="Open terrace or broad window geometry catching clean late-afternoon warmth with rich depth.",
        falloff_vi="Viền sáng 3200K chuyển mịn trên bờ vai mà không làm bệt tương phản vùng mặt.",
        falloff_en="Controlled 3200K edge wrap lifting contours gently while preserving crisp micro-contrast on the shadowed face.",
        avpm_safe_vi="Giờ vàng AVPM sạch: nắng chiều ấm êm qua lớp mây mỏng, tuyệt đối không hạt bụi vàng hay lóe ống kính.",
        avpm_safe_en="Clean matte golden-hour diffusion without atmospheric dust sparkles, starbursts or lens flares.",
    ),
    "golden-hour-side-window": _setup(
        key_id="golden-hour-side-window",
        name_vi="Nắng Xiên Giờ Vàng Qua Cửa Sổ Bên (4:1 Tương phản Ấm–Mát)",
        name_en="Golden Hour Low Side-Window Shaft (4:1 Warm-Cool Contrast)",
        category="golden-hour",
        contrast_ratio="4:1",
        key_kelvin=3400,
        fill_kelvin=5600,
        rim_kelvin=3200,
        recommended_subjects=("family_drama", "product_macro", "pharmacist"),
        key_vi="Nắng chiều 3400K xiên ngang qua khung cửa chớp/rèm bên trái, tạo vệt sáng ấm mềm lên mặt và mặt bàn nhưng tránh cắt ngang mắt gây gắt.",
        key_en="Low 3400K late-day sun streaming laterally through set-left blinds, painting controlled warm light across face and tabletop while avoiding harsh eye stripes.",
        fill_vi="Ánh trời xanh dịu từ cửa sổ phía sau/hắt tường mát 5600K (tỷ lệ 4:1, -2 EV) tạo đối vị màu ấm–mát điện ảnh.",
        fill_en="Cool sky ambient room fill (5600K, 4:1 ratio, -2 EV) creating refined warm-key vs cool-shadow separation.",
        rim_vi="Ánh phản xạ vàng ấm 3200K từ mảng tường gần cửa sổ viền nhẹ phía sau vai.",
        rim_en="Warm 3200K wall bounce softly catching the rear shoulder contour.",
        practical_vi="Đường cắt bóng mềm từ khung cửa gỗ trên tường hậu cảnh tạo chiều sâu thời gian buổi chiều tà.",
        practical_en="Soft architectural window-frame shadow falloff across the background wall anchoring late-afternoon time of day.",
        falloff_vi="Chuyển sáng nhanh từ dải nắng xiên sang nền phòng mát dịu giúp chủ thể tách bật tự nhiên.",
        falloff_en="Crisp transition from the warm lateral shaft into cool ambient shadow lifting subject dimensionality.",
        avpm_safe_vi="Vệt nắng chiều tản mịn qua voan mỏng, giữ bề mặt bàn gỗ mộc lì và sắc da trung thực 0% loá.",
        avpm_safe_en="Veiled soft-edged golden shaft through sheer fabric, maintaining matte surfaces and zero bright glare.",
    ),
    "loop-soft-pharmacist": _setup(
        key_id="loop-soft-pharmacist",
        name_vi="Soft Loop 3 điểm Chuyên gia Tư vấn (2.2:1 Tin cậy Chuẩn Phòng Tư vấn)",
        name_en="Soft Loop 3-Point Pharmacist Consultation Setup (2.2:1 Trustworthy)",
        category="talking-head",
        contrast_ratio="2.2:1",
        key_kelvin=5200,
        fill_kelvin=5200,
        rim_kelvin=5400,
        recommended_subjects=("pharmacist", "clinic_interior"),
        key_vi="Đèn chính đặt chếch 30° bên trái và cao hơn tầm mắt 18° qua hệ Book-Light tản lụa 120cm (5200K), tạo bóng Loop nhỏ mềm cạnh cánh mũi và tránh lóa kính.",
        key_en="Key light placed 30° camera-left and +18° above eye level through a 120cm Book-Light rig (5200K), casting a clean subtle nose-loop shadow while preventing eyeglass glare.",
        fill_vi="Tấm hắt sáng trắng bên phải (5200K, tỷ lệ 2.2:1, -1.1 EV) giữ độ khối tự nhiên cho gò má nhưng vẫn thân thiện dễ gần.",
        fill_en="Matte white bounce board on camera-right (5200K, 2.2:1 ratio, -1.1 EV) keeping approachable warmth with subtle facial modelling.",
        rim_vi="Đèn tóc/vai trên cao phía sau (5400K, -1 EV) đánh tách gọn bờ vai áo trắng khỏi kệ gỗ/phòng tư vấn phía sau.",
        rim_en="Overhead rear hair/shoulder separation light (5400K, -1 EV) cleanly outlining the white coat against consultation shelves.",
        practical_vi="Ánh đèn hắt kệ tư vấn phía sau giữ ở mức -1.2 EV (4200K) tạo nền ấm nhẹ mà không làm rối mặt người nói.",
        practical_en="Subtle 4200K practical shelf accents held at -1.2 EV behind the speaker to build depth without distracting from the face.",
        falloff_vi="Vùng sáng chính tập trung gọn từ đỉnh đầu đến mặt bàn, hai mép khung dịu dần giúp chữ phụ đề nổi rõ.",
        falloff_en="Focused falloff holding clean exposure on face and desk while gently rolling down toward frame edges for clean subtitle contrast.",
        avpm_safe_vi="Sắc độ 5200K chuẩn y tế mộc mạc, da lì tự nhiên, áo blouse giữ chi tiết nếp vải 0% cháy sáng.",
        avpm_safe_en="True-to-life 5200K clinical neutrality, natural matte skin texture, zero specular hotspot on coat or skin.",
    ),
    "book-light-clamshell": _setup(
        key_id="book-light-clamshell",
        name_vi="Book-Light Vỏ Sò Siêu Mềm (1.6:1 Mịn Da Không Che Lỗ Chân Lông)",
        name_en="Ultra-Soft Book-Light Clamshell Setup (1.6:1 Velvet Skin)",
        category="studio-beauty",
        contrast_ratio="1.6:1",
        key_kelvin=5200,
        fill_kelvin=5200,
        rim_kelvin=5500,
        recommended_subjects=("pharmacist", "product_macro"),
        key_vi="Đèn chính đánh gián tiếp vào phông vải trắng rồi xuyên tiếp qua khung tản 1/2 Grid (5200K) đặt lệch 35°, tạo ánh sáng bọc lụa cực êm.",
        key_en="Indirect LED bounced into bleached muslin and pushed through a 1/2 Grid diffusion frame (5200K) at 35° off-axis, producing ultra-creamy wrap-around key light.",
        fill_vi="Mặt bàn sáng mịn hoặc tấm hắt dưới ngang ngực (1.6:1, -0.7 EV) nâng êm vùng tối dưới cằm và tạo điểm sáng tự nhiên trong con ngươi.",
        fill_en="Lower white reflector / light tabletop bounce (1.6:1 ratio, -0.7 EV) softly filling chin shadows and placing clean twin catchlights in both eyes.",
        rim_vi="Đèn viền lông vũ từ trên cao chếch sau (5500K, -1 EV) tạo đường nét thanh thoát quanh mái tóc.",
        rim_en="Feathered high-rear rim light (5500K, -1 EV) drawing an airy clean contour around hair and shoulders.",
        practical_vi="Hậu cảnh trung tính sạch gọn không điểm sáng rối mắt, giữ tập trung tuyệt đối vào biểu cảm tư vấn.",
        practical_en="Clean neutral out-of-focus background keeping undivided visual focus on facial micro-expressions.",
        falloff_vi="Độ chuyển sáng–tối mềm như nhung trên gò má, bảo toàn 100% kết cấu da thật không bệt sáp.",
        falloff_en="Velvet-smooth cheek roll-off preserving 100% authentic skin micro-texture without plastic smoothing.",
        avpm_safe_vi="Ánh sáng tản gián tiếp 2 tầng hoàn toàn không tạo bóng dầu hay điểm chói lấp lánh.",
        avpm_safe_en="Double-bounced matte illumination eliminating oily hotspots and synthetic sheen.",
    ),
    "split-chiaroscuro-tension": _setup(
        key_id="split-chiaroscuro-tension",
        name_vi="Split Chiaroscuro Kịch tính Xung đột 90° (8:1 Cao Trào K4)",
        name_en="90-Degree Split Chiaroscuro Tension Setup (8:1 Dramatic Conflict)",
        category="portrait-drama",
        contrast_ratio="8:1",
        key_kelvin=4400,
        fill_kelvin=5800,
        rim_kelvin=6000,
        recommended_subjects=("family_drama",),
        key_vi="Đèn chính Fresnel có cửa chắn sáng đặt ngang 90° bên trái chủ thể (4400K), chiếu sáng sắc nét nửa khuôn mặt và dìm nửa còn lại vào bóng tối kịch tính.",
        key_en="Barndoor-controlled key positioned 90° laterally on set-left (4400K), slicing crisp light across one side of the face while leaving the far side in deep dramatic shadow.",
        fill_vi="Dùng cờ đen Negative Fill hút sạch ánh sáng dội ở tỷ lệ cao 8:1 (-3 EV), chỉ chừa lại tia sáng li ti ở khóe mắt tối.",
        fill_en="Black negative-fill flag absorbing bounce at an 8:1 contrast ratio (-3 EV), preserving just enough ambient eye detail on the shadow side.",
        rim_vi="Đèn viền mát 6000K hắt từ khe cửa/hành lang phía sau bên tối, vẽ nét mảnh tách gáy và vai khỏi bóng đêm.",
        rim_en="Cool 6000K doorway/corridor sliver rim light tracing a sharp edge along the shadow-side jaw and shoulder.",
        practical_vi="Hậu cảnh hành lang tối sâu, có nguồn sáng khe cửa làm lý do vật lý cho tia tách viền.",
        practical_en="Deep darkened interior corridor with a distant doorway light motivating the cool rear edge slice.",
        falloff_vi="Độ tương phản mạnh và rơi sáng đột ngột chỉ trong nửa mét phía sau nhân vật.",
        falloff_en="Steep inverse-square falloff dropping the background into rich charcoal shadow behind the actor.",
        avpm_safe_vi="Giữ bóng đổ sâu gọn và trung thực, không thêm khói giả hay vệt lóe ống kính.",
        avpm_safe_en="Clean, disciplined chiaroscuro contrast without artificial smoke beams or lens flares.",
    ),
    "broad-editorial-clinic": _setup(
        key_id="broad-editorial-clinic",
        name_vi="Daylight Biên tập Mở Rộng Phòng Khám (2:1 Sạch Sẽ Cao Cấp)",
        name_en="Broad Editorial Daylight Clinic Interior Setup (2:1 Open Medical)",
        category="interior-clinic",
        contrast_ratio="2:1",
        key_kelvin=5400,
        fill_kelvin=5400,
        rim_kelvin=4000,
        recommended_subjects=("clinic_interior", "pharmacist"),
        key_vi="Hệ đèn trần tản sáng rộng 5400K kết hợp ánh sáng cửa kính lớn ban ngày (CRI 97), phủ đều ánh sáng trung tính sạch không ám xanh lên gạch, kính và áo bác sĩ.",
        key_en="Broad 5400K diffused daylight array paired with large glass facade skylight (CRI 97), bathing medical glass, cabinetry and white coats in spotless neutral light.",
        fill_vi="Ánh sáng phản xạ từ sàn sáng và tường trắng sạch (tỷ lệ 2:1, -1 EV) giữ mọi góc phòng khám thoáng đãng.",
        fill_en="Clean architectural bounce from bright flooring and matte walls (2:1 ratio, -1 EV) maintaining open airy clarity across the clinic.",
        rim_vi="Đèn hắt hốc trần và tủ thuốc ấm nhẹ 4000K tạo lớp chiều sâu sang trọng phía sau không gian chính.",
        rim_en="Recessed 4000K architectural cove and cabinet strips separating foreground figures from deep medical room layers.",
        practical_vi="Đèn âm trần thực tế đồng bộ tần số chống nhấp nháy tuyệt đối ở 24/30fps.",
        practical_en="Flicker-free architectural downlights and linear coves synced cleanly for 24/30fps motion.",
        falloff_vi="Phân bố sáng đều khắp không gian phòng khám với vùng tối dịu dưới gầm bàn và khe tủ để giữ khối 3D.",
        falloff_en="Balanced spatial illumination retaining subtle ambient occlusion under desks and cabinetry for 3D depth.",
        avpm_safe_vi="Ánh sáng y tế chuẩn sạch trung tính, 0% phản xạ lóa gắt trên bề mặt kính hay sàn gạch.",
        avpm_safe_en="Spotless neutral medical lighting with controlled matte glass reflections and zero glare hotspots.",
    ),
    "motivated-cool-night-interior": _setup(
        key_id="motivated-cool-night-interior",
        name_vi="Ánh Trăng Đêm Mát + Đèn Bàn Ấm Cô Độc (5:1 Tự Sự Đêm)",
        name_en="Motivated Cool Night Moonlight + Warm Desk Practical (5:1 Quiet Drama)",
        category="motivated-natural",
        contrast_ratio="5:1",
        key_kelvin=6200,
        fill_kelvin=6000,
        rim_kelvin=2800,
        recommended_subjects=("family_drama",),
        key_vi="Ánh sáng đêm xanh xám dịu 6200K xuyên qua kính cửa sổ từ bên phải (-0.5 EV), giữ sắc đêm tĩnh lặng nhưng vẫn thấy rõ nét biểu cảm.",
        key_en="Cool slate-blue moonlight (6200K) diffused through set-right window glass (-0.5 EV), holding quiet nocturnal mood while keeping facial emotion clear.",
        fill_vi="Giữ tương phản đêm 5:1 (-2.3 EV) với cờ đen chắn phía đối diện để không bị bẹt xám.",
        fill_en="Deep nocturnal 5:1 ratio (-2.3 EV) controlled with negative fill so shadows stay rich rather than muddy.",
        rim_vi="Đèn ngủ hoặc đèn bếp vàng ấm 2800K ở phía sau tạo viền sáng ấm áp gợi cảm giác nhớ nhà và đối lập nhiệt độ màu.",
        rim_en="Warm 2800K bedside or kitchen pendant practical behind the subject etching comforting amber separation against the cool room.",
        practical_vi="Một chụp đèn nhỏ ấm 2800K ở hậu cảnh làm điểm neo ánh sáng đêm chân thật.",
        practical_en="Single 2800K warm tabletop practical glowing naturally in the background depth.",
        falloff_vi="Ánh trăng lạnh rơi dịu qua vai vào phòng tối, quầng sáng ấm từ đèn bàn giữ khu trú gọn quanh bàn.",
        falloff_en="Gentle moonlight falloff fading across the room while the warm practical pool stays localized around its shade.",
        avpm_safe_vi="Đêm tĩnh chân thực không hạt giả hay sương khói neon màu mè.",
        avpm_safe_en="Authentic quiet night lighting free of neon color washes or synthetic haze.",
    ),
    "overhead-surgical-clean": _setup(
        key_id="overhead-surgical-clean",
        name_vi="Soft Bank Trần Y Khoa + Viền Kép Chuyên Nghiệp (1.8:1)",
        name_en="Clinical Overhead Soft Bank + Dual Rim (1.8:1 Sterile Precision)",
        category="interior-clinic",
        contrast_ratio="1.8:1",
        key_kelvin=5600,
        fill_kelvin=5600,
        rim_kelvin=5800,
        recommended_subjects=("clinic_interior", "pharmacist"),
        key_vi="Cụm Soft Bank trần cỡ lớn 180×180cm (5600K) nghiêng nhẹ 20° về phía trước để hốc mắt vẫn sáng rõ không bị bóng gấu trúc.",
        key_en="Large 180x180cm overhead diffused clinical soft bank (5600K) angled 20° forward so eye sockets stay bright without raccoon shadows.",
        fill_vi="Mặt bàn khám/tư vấn màu sáng tự nhiên hắt ngược nhẹ (1.8:1, -0.8 EV) giúp thao tác bàn tay rõ nét từng chi tiết.",
        fill_en="Clean matte examination tabletop bounce (1.8:1 ratio, -0.8 EV) lifting shadows beneath hands and chin.",
        rim_vi="Hai dải LED chuẩn y khoa 5800K đối xứng dọc vách kính phòng sau tạo khung chiều sâu hiện đại.",
        rim_en="Symmetric 5800K cool-neutral edge illumination along rear frosted glass partitions creating disciplined clinical depth.",
        practical_vi="Hệ trần sáng đồng nhất chuẩn phòng khám quốc tế không sai lệch màu sắc da.",
        practical_en="Uniform medical ceiling soft panels calibrated for accurate skin and clinical equipment colors.",
        falloff_vi="Chuyển sáng cực êm từ vùng thao tác trung tâm ra xung quanh, không tạo vệt bóng nhiều lớp do đa nguồn đèn.",
        falloff_en="Single-dominant overhead roll-off eliminating distracting multi-shadow floor artifacts.",
        avpm_safe_vi="Ánh sáng phòng chuẩn sạch tuyệt đối, bề mặt bàn y tế lì không phản chói.",
        avpm_safe_en="Clean matte surgical-grade illumination with zero glossy glare across tabletops.",
    ),
    "cross-key-dialogue-two-shot": _setup(
        key_id="cross-key-dialogue-two-shot",
        name_vi="Cross-Key Đối Thoại 2 Người Khớp Trục 180° (2.8:1)",
        name_en="Motivated Cross-Key Two-Shot Dialogue (2.8:1 Axis-Locked)",
        category="dialogue-axis",
        contrast_ratio="2.8:1",
        key_kelvin=4800,
        fill_kelvin=4800,
        rim_kelvin=3600,
        recommended_subjects=("family_drama", "pharmacist"),
        key_vi="Bố trí đèn chính chéo phía xa máy (Far-side Key 4800K) dựa theo cửa sổ/đèn phòng chung cho cả hai nhân vật, bảo đảm bóng mặt luôn đổ về phía ngoài ống kính khi cắt đảo góc trục 180°.",
        key_en="Far-side motivated cross-key setup (4800K) anchored to one shared room window/fixture so facial shadows consistently fall toward the camera-side cheek across 180°-axis reverse cuts.",
        fill_vi="Ánh sáng phản xạ tự nhiên giữa hai người ở mức 2.8:1 (-1.4 EV) giữ sự kết nối cảm xúc đối thoại.",
        fill_en="Shared room ambient fill at 2.8:1 (-1.4 EV) preserving balanced eye-line clarity between speaker and listener.",
        rim_vi="Đèn hắt nhẹ 3600K đối chéo sau gáy từng nhân vật giúp tách hai chủ thể khỏi cùng một mặt phẳng nền.",
        rim_en="Matched 3600K cross-rim kickers on each actor separating foreground and background silhouettes cleanly.",
        practical_vi="Mốc cửa sổ và đèn phòng giữ cố định đúng vị trí địa lý trên sơ đồ trường quay qua toàn bộ chuỗi cảnh đối thoại.",
        practical_en="Window and lamp practical positions remain geographically locked across every reverse shot in the scene.",
        falloff_vi="Độ sáng giữa hai nhân vật cân bằng trong khoảng ±0.2 stop để cắt dựng nối câu không bị giật độ sáng.",
        falloff_en="Luminance balanced within ±0.2 stops between both characters for seamless shot-reverse-shot matching.",
        avpm_safe_vi="Ánh sáng đối thoại tự nhiên êm mắt, giữ nguyên sắc da đồng nhất giữa các cú máy nối nhau.",
        avpm_safe_en="Cohesive, low-glare natural dialogue lighting holding consistent skin tone across cuts.",
    ),
    "macro-specular-strip-diffusion": _setup(
        key_id="macro-specular-strip-diffusion",
        name_vi="Macro Dual Strip-Softbox Chuyển Sắc Mịn Bề Mặt (2.5:1)",
        name_en="Macro Dual Strip-Softbox Gradient Reflection Setup (2.5:1)",
        category="product-macro",
        contrast_ratio="2.5:1",
        key_kelvin=5500,
        fill_kelvin=5500,
        rim_kelvin=5600,
        recommended_subjects=("product_macro",),
        key_vi="Đèn Strip-Softbox đứng 30×120cm đánh qua tấm mica mờ Scrim bên trái (5500K), vẽ dải sáng chuyển sắc liền mạch mượt mà dọc thân vật liệu hoặc giọt chất lỏng.",
        key_en="Vertical 30x120cm strip softlight pushed through a frosted acrylic diffusion scrim on set-left (5500K), painting an unbroken smooth specular gradient across curved glass or serum.",
        fill_vi="Tấm hắt trắng đối diện (2.5:1, -1.3 EV) kèm dải cờ đen mỏng định hình đường viền tối sắc nét cho cạnh vật thể.",
        fill_en="Opposing matte white bounce card (2.5:1 ratio, -1.3 EV) flanked by narrow black flags to define crisp dark edges.",
        rim_vi="Nguồn hắt ngược dịu 5600K tách bề mặt chất liệu khỏi phông tối hoặc phông đá tự nhiên.",
        rim_en="Soft 5600K rear edge separation lifting contour cleanly from dark slate or neutral stone surface.",
        practical_vi="Dùng thanh tản ánh sáng phẳng chuẩn studio macro, không để lộ khung đèn lởm chởm trong hình.",
        practical_en="Seamless studio macro diffusion gradient with clean unbroken reflections free of cluttered studio reflections.",
        falloff_vi="Chuyển gradient ánh sáng đều đặn trong vùng nét mỏng 2–6mm của ống Macro 100mm.",
        falloff_en="Smooth optical light gradient across the thin 2-6mm focal slice of a 100mm macro barrel.",
        avpm_safe_vi="Dải chuyển sáng lụa lì sạch 0% hạt lóe sáng, không tạo sao 4 cánh hay tia lấp lánh trên cạnh kính.",
        avpm_safe_en="Clean matte satin gradient transitions with zero specular starbursts, glints or shimmer.",
    ),
    "macro-backlight-caustic-translucency": _setup(
        key_id="macro-backlight-caustic-translucency",
        name_vi="Macro Ngược Sáng Xuyên Thấu Chất Lỏng & Thảo Mộc (3:1)",
        name_en="Macro Transmissive Backlight for Liquids & Botanicals (3:1)",
        category="product-macro",
        contrast_ratio="3:1",
        key_kelvin=4600,
        fill_kelvin=5200,
        rim_kelvin=4800,
        recommended_subjects=("product_macro",),
        key_vi="Nguồn ngược sáng tản đều đặt trực tiếp phía sau bình trà, sợi yến hay dung dịch thảo mộc (4600K), làm rực sáng tự nhiên độ trong suốt, bọt khí và làn hơi nước.",
        key_en="Collimated diffused backlight panel placed directly behind the infusion, bird's nest strands or liquid (4600K), illuminating internal translucency, suspended droplets and steam curls.",
        fill_vi="Thẻ sáng mềm từ trên chếch trước (5200K, tỷ lệ 3:1, -1.5 EV) đọc rõ bề mặt phía trước mà không làm phẳng độ trong.",
        fill_en="Soft overhead-front bounce card (5200K, 3:1 ratio, -1.5 EV) holding clean front surface detail without flattening translucency.",
        rim_vi="Cặp cờ đen kẹp hai bên nguồn hậu giúp mép ngoài ly/chất liệu hiện đường viền tối sắc nét.",
        rim_en="Twin black side gobos flanking the rear diffusion panel to carve crisp dark refraction edges along the glass.",
        practical_vi="Sân khấu macro gọn sạch với hơi ấm hoặc chất lỏng tự nhiên là nguồn khúc xạ chính.",
        practical_en="Minimal uncluttered macro stage driven purely by organic liquid translucency and rising warmth.",
        falloff_vi="Ánh sáng tập trung xuyên qua tâm chất lỏng rồi tắt nhanh ra phông tối xung quanh.",
        falloff_en="Light concentrates through the translucent core and falls rapidly into clean dark surroundings.",
        avpm_safe_vi="Khúc xạ tự nhiên trung thực của trà và nước trong, 0% hạt ánh kim hay bụi vàng nhân tạo.",
        avpm_safe_en="Truthful natural liquid translucency with zero synthetic sparkle particles or artificial shimmer.",
    ),
    "macro-raking-texture-side": _setup(
        key_id="macro-raking-texture-side",
        name_vi="Macro Ánh Sáng Rà Ngang 15° Đọc Kết Cấu (4.5:1)",
        name_en="Macro 15-Degree Raking Side Key for Micro-Texture (4.5:1)",
        category="product-macro",
        contrast_ratio="4.5:1",
        key_kelvin=4800,
        fill_kelvin=5200,
        rim_kelvin=5000,
        recommended_subjects=("product_macro",),
        key_vi="Đèn rà sát mặt bàn ở góc thấp 15° từ bên trái (4800K), lướt ngang qua vân gỗ, sợi thảo mộc khô, hạt bột mịn hoặc thớ lụa để nổi khối kết cấu vi mô.",
        key_en="Low 15° raking side key from set-left (4800K) skimming across wood grain, dried botanicals, powder granules or silk weave to reveal crisp tactile relief.",
        fill_vi="Phông lụa trên cao hắt nhẹ (5200K, 4.5:1, -2.2 EV) giữ chi tiết trong các rãnh tối của bề mặt.",
        fill_en="Gentle overhead silk fill (5200K, 4.5:1 ratio, -2.2 EV) keeping micro-shadow troughs readable.",
        rim_vi="Viền sáng 5000K nhẹ từ phía sau tách đỉnh hạt hoặc làn khói mảnh khỏi nền tối.",
        rim_en="Subtle 5000K rear kicker lifting top texture crests and delicate vapor against the dark backdrop.",
        practical_vi="Hoàn toàn không bày đồ thừa; ánh sáng chỉ đi trên mặt vật liệu mộc.",
        practical_en="Zero tabletop clutter; raking light interacts solely with the organic surface material.",
        falloff_vi="Góc tới thấp tạo bóng đổ dài mềm giúp mắt người xem cảm nhận rõ độ nhám và độ mịn chất liệu.",
        falloff_en="Low-angle grazing incidence casts fine micro-shadows conveying authentic tactile depth.",
        avpm_safe_vi="Tôn vinh thớ thảo mộc và mặt gỗ tự nhiên chân thực, tuyệt đối không ánh kim tuyến giả.",
        avpm_safe_en="Honest botanical and natural wood grain rendering with zero synthetic metallic sparkle.",
    ),
    "golden-hour-clinic-morning": _setup(
        key_id="golden-hour-clinic-morning",
        name_vi="Nắng Mai Ấm Nhẹ Phòng Khám Khỏe Mạnh (2.4:1 Hồi Phục)",
        name_en="Crisp Morning Golden-Sun Clinic Wellness Setup (2.4:1 Recovery)",
        category="golden-hour",
        contrast_ratio="2.4:1",
        key_kelvin=4600,
        fill_kelvin=5400,
        rim_kelvin=4300,
        recommended_subjects=("clinic_interior", "pharmacist", "family_drama"),
        key_vi="Ánh nắng sáng sớm ấm nhẹ 4600K lọt qua rèm sáo cao bên trái hòa cùng nguồn tản sáng phòng sạch 5400K, gợi năng lượng hồi phục buổi sáng.",
        key_en="Gentle 4600K morning sunlight entering high set-left blinds blended with soft 5400K clinic ambient fill, evoking fresh recovery and vitality.",
        fill_vi="Tường màu kem ngà hắt sáng tự nhiên (2.4:1, -1.2 EV) giữ không gian sáng sủa nhưng ấm áp hơn ánh trắng lạnh bệnh viện.",
        fill_en="Warm ivory interior wall bounce (2.4:1 ratio, -1.2 EV) keeping the clinic inviting and reassuring rather than cold sterile white.",
        rim_vi="Vệt nắng mai 4300K lướt nhẹ qua chậu cây xanh và viền vai nhân vật phía sau.",
        rim_en="Soft 4300K morning rim grazing interior greenery and shoulder contours in the background.",
        practical_vi="Cửa kính sảnh phòng khám đón ánh sáng buổi sáng thanh sạch kết hợp đèn hắt tủ dịu.",
        practical_en="Clinic glass frontage welcoming fresh morning light harmonized with warm subtle shelf LEDs.",
        falloff_vi="Ánh sáng buổi sáng mềm êm, không gắt bóng trên mặt bệnh nhân và bác sĩ.",
        falloff_en="Soft morning gradient preserving welcoming expressions on both clinician and patient.",
        avpm_safe_vi="Nắng sớm qua kính tản mờ tự nhiên, 0% tia lóa chói mắt hay hạt sáng bay.",
        avpm_safe_en="Clean frosted morning daylight with zero blinding flares or floating sparkles.",
    ),
    "soft-cloudy-daylight-natural": _setup(
        key_id="soft-cloudy-daylight-natural",
        name_vi="Trời Mây Tản Sáng Tự Nhiên 100% (1.7:1 Chuẩn Mộc Đời Thực)",
        name_en="Overcast Open-Shade Natural Daylight (1.7:1 True Documentary)",
        category="motivated-natural",
        contrast_ratio="1.7:1",
        key_kelvin=5800,
        fill_kelvin=5600,
        rim_kelvin=5600,
        recommended_subjects=("pharmacist", "family_drama", "clinic_interior"),
        key_vi="Ánh sáng trời nhiều mây tự nhiên 5800K qua cửa sổ lớn như một softbox khổng lồ, cho màu da trung thực 100% và bóng đổ cực kỳ dịu mắt.",
        key_en="Natural 5800K overcast sky daylight streaming through a broad window like a giant overhead softbox, yielding 100% truthful skin color and feather-soft shadows.",
        fill_vi="Hắt sáng tự nhiên từ mặt bàn sáng và nền phòng (1.7:1, -0.8 EV) giữ chi tiết vùng tối tự nhiên không dùng đèn nhân tạo lộ liễu.",
        fill_en="Natural desk and ambient floor bounce (1.7:1 ratio, -0.8 EV) retaining effortless natural detail without obvious artificial fixtures.",
        rim_vi="Ánh tách viền tự nhiên từ hành lang/cửa sổ đối diện (5600K) vừa đủ tách nhân vật khỏi nền.",
        rim_en="Subtle 5600K ambient hallway/window separation gently lifting the subject from the background.",
        practical_vi="Không dùng đèn màu hay hiệu ứng sân khấu; toàn bộ cảnh giữ tinh thần phóng sự tài liệu chân thực.",
        practical_en="Zero colored practical gimmicks; preserves authentic documentary realism throughout the frame.",
        falloff_vi="Chuyển sáng đều và chậm rãi từ trước ra sau, lý tưởng cho cảnh tư vấn sức khỏe tin cậy.",
        falloff_en="Smooth, unhurried front-to-back falloff ideal for credible health and wellness storytelling.",
        avpm_safe_vi="Chuẩn mực AVPM mộc sạch hoàn hảo: da thật, ánh sáng tự nhiên 100%, 0% Bling.",
        avpm_safe_en="Benchmark AVPM clean daylight standard: truthful natural tones, zero embellishments, 0% Bling.",
    ),
    "tungsten-dining-hearth-3200k": _setup(
        key_id="tungsten-dining-hearth-3200k",
        name_vi="Đèn Bàn Ăn Ấm 3200K Quây Quần Gia Đình (3.2:1)",
        name_en="Warm 3200K Dining / Living Hearth Practicals (3.2:1 Family Warmth)",
        category="motivated-natural",
        contrast_ratio="3.2:1",
        key_kelvin=3200,
        fill_kelvin=3000,
        rim_kelvin=5200,
        recommended_subjects=("family_drama", "product_macro"),
        key_vi="Đèn thả bàn ăn chụp vải lanh (3200K) chiếu gom ấm áp xuống trung tâm bàn gỗ và gương mặt các thành viên gia đình đang ngồi đối diện nhau.",
        key_en="Linen-skirted overhead dining pendant (3200K) casting a warm pooled glow across the wooden table center and the faces seated around it.",
        fill_vi="Ánh sáng phản xạ từ mặt bàn ăn và khăn trải bàn ấm (3000K, tỷ lệ 3.2:1, -1.6 EV) làm dịu bóng dưới cằm khi nói chuyện.",
        fill_en="Warm tabletop bounce rising from the dining surface (3000K, 3.2:1 ratio, -1.6 EV) softening chin shadows during dinner dialogue.",
        rim_vi="Ánh chiều tà/hành lang mát dịu 5200K ở cửa sổ phía sâu hậu cảnh tạo lớp chiều sâu ấm–lạnh sang trọng.",
        rim_en="Subtle 5200K twilight hallway or window cool fill in the background separating the warm foreground family table.",
        practical_vi="Đèn thả bàn ăn là nguồn sáng chính nhìn thấy hợp lý, kết hợp đèn hắt tủ bếp ấm áp phía sau.",
        practical_en="Overhead dining pendant visible or motivated directly above frame paired with soft warm kitchen cabinet accents.",
        falloff_vi="Quầng sáng tập trung ấm cúng quanh bàn ăn rồi tối dịu dần ra bốn góc phòng.",
        falloff_en="Intimate pooled falloff centered on the family table rolling gently into cozy shadow toward room corners.",
        avpm_safe_vi="Ánh đèn cơm nhà ấm áp tự nhiên, giữ bát đĩa và mặt bàn sạch gọn, 0% hạt sáng phô trương.",
        avpm_safe_en="Authentic warm home-dining illumination keeping tableware matte and natural with zero synthetic sparkle.",
    ),
}

assert len(LIGHTING_LIBRARY) == 18, f"Expected 18 setups, found {len(LIGHTING_LIBRARY)}"

LIGHTING_ALIASES: dict[str, str] = {
    **{k: k for k in LIGHTING_LIBRARY},
    "rembrandt-3-point": "rembrandt",
    "rembrandt_3_point": "rembrandt",
    "butterfly": "butterfly-high-key",
    "butterfly_high_key": "butterfly-high-key",
    "high-key": "butterfly-high-key",
    "warm-window": "warm-window-practicals",
    "warm_window_practicals": "warm-window-practicals",
    "golden-hour": "golden-hour-backlight-haze",
    "golden-hour-backlight": "golden-hour-backlight-haze",
    "golden-side": "golden-hour-side-window",
    "loop": "loop-soft-pharmacist",
    "book-light": "book-light-clamshell",
    "clamshell": "book-light-clamshell",
    "split": "split-chiaroscuro-tension",
    "chiaroscuro": "split-chiaroscuro-tension",
    "clinic-broad": "broad-editorial-clinic",
    "night-moonlight": "motivated-cool-night-interior",
    "surgical-overhead": "overhead-surgical-clean",
    "cross-key": "cross-key-dialogue-two-shot",
    "macro-strip": "macro-specular-strip-diffusion",
    "macro-backlight": "macro-backlight-caustic-translucency",
    "macro-raking": "macro-raking-texture-side",
    "clinic-morning": "golden-hour-clinic-morning",
    "cloudy-daylight": "soft-cloudy-daylight-natural",
    "overcast": "soft-cloudy-daylight-natural",
    "dining-3200k": "tungsten-dining-hearth-3200k",
}

SUBJECT_DEFAULT_LIGHTING: dict[str, str] = {
    "pharmacist": "loop-soft-pharmacist",
    "family_drama": "warm-window-practicals",
    "product_macro": "macro-specular-strip-diffusion",
    "clinic_interior": "broad-editorial-clinic",
}

SUBJECT_PROFILES: dict[str, dict] = {
    "pharmacist": {
        "id": "pharmacist",
        "label_vi": "Dược sĩ / Chuyên gia tư vấn ngồi bàn",
        "label_en": "Pharmacist / Specialist Desk Consultation",
        "guidance_vi": (
            "Ưu tiên điểm sáng long lanh tự nhiên trong con ngươi (10h/2h), giữ sắc trắng áo blouse không cháy "
            "lốp chi tiết (>92 IRE), nâng góc đèn chính ≥20° tránh phản chiếu lên mắt kính và giữ bề mặt bàn gọn sạch."
        ),
        "guidance_en": (
            "Prioritize clean eye catchlights (10/2 o'clock), protect white lab coat textile highlights from clipping, "
            "elevate key >=20° to avoid eyeglass reflections, and keep consultation tabletop clean."
        ),
    },
    "family_drama": {
        "id": "family_drama",
        "label_vi": "Phim ngắn / K4 Chuyện Trong Nhà (Đối thoại gia đình)",
        "label_en": "Family Drama / Narrative Dialogue",
        "guidance_vi": (
            "Ưu tiên nguồn sáng thực tế hợp lý trong nhà (cửa sổ, đèn bàn, đèn thả), khóa hướng bóng đổ đồng nhất "
            "khi cắt đảo góc theo trục 180° và giữ chiều sâu biểu cảm gương mặt tự nhiên."
        ),
        "guidance_en": (
            "Anchor lighting to motivated household practicals (windows, table lamps, pendants), lock consistent shadow "
            "side across 180-degree reverse cuts, and preserve authentic facial micro-contrast."
        ),
    },
    "product_macro": {
        "id": "product_macro",
        "label_vi": "Đặc tả Chất liệu & Cận cảnh Macro (100mm)",
        "label_en": "Tactile Material & Macro Cinematography",
        "guidance_vi": (
            "Kiểm soát dải phản chiếu mượt qua phông tản mica/lụa và cờ đen định viền, làm rõ độ trong chất lỏng "
            "hoặc thớ vật liệu ở khoảng cách nét mỏng 2–6mm."
        ),
        "guidance_en": (
            "Control smooth surface gradients with acrylic scrims and black edge flags, revealing liquid translucency "
            "and micro-texture within a 2-6mm macro focus slice."
        ),
    },
    "clinic_interior": {
        "id": "clinic_interior",
        "label_vi": "Không gian Phòng khám / Cơ sở Y tế & Thẩm mỹ",
        "label_en": "Clinic Interior / Medical & Wellness Space",
        "guidance_vi": (
            "Cân bằng nhiệt độ màu chuẩn y khoa giữa đèn trần chống nhấp nháy (5400–5600K) và đèn hắt kệ ấm (4000K), "
            "tránh ám xanh/tím lên da người, kiểm soát độ chói trên mặt kính và sàn gạch bóng."
        ),
        "guidance_en": (
            "Balance flicker-free clinical overhead banks (5400-5600K) against warm architectural coves (4000K), "
            "maintain neutral skin fidelity free of fluorescent green casts, and tame glass/tile glare."
        ),
    },
}

ENGINE_LIGHTING_CONTRACTS: dict[str, dict] = {
    "gemini-pro": {
        "display_name": "Gemini Web Pro",
        "video_mode": "single-take-prompt",
        "rule_vi": (
            "Khóa phơi sáng và cân bằng trắng xuyên suốt trọn cú 1 mạch (không tự động đổi độ sáng giữa chừng); "
            "giữ nguyên vị trí cửa sổ/đèn thực tế và chiều đổ bóng từ frame đầu tới frame cuối."
        ),
        "rule_en": (
            "Lock exposure and white balance continuously across the single take (zero auto-exposure pumping or Kelvin "
            "drift); preserve exact practical positions and shadow direction from frame one to final frame."
        ),
    },
    "flow": {
        "display_name": "Google Flow Veo (Chế độ Thành phần / Ingredients)",
        "video_mode": "reference",
        "max_reference_ingredients": 3,
        "rule_vi": (
            "Neo chặt hướng sáng, chiều dài bóng đổ và nhiệt độ màu Kelvin khớp tuyệt đối với tối đa 3 ảnh thành phần "
            "(@mention Ingredients); không tự ý đổi hướng key light làm lệch tông da hay sai bóng vật liệu tham chiếu."
        ),
        "rule_en": (
            "Bind key direction, shadow geometry and Kelvin balance directly to the attached Ingredients references "
            "(videoMode=reference, max 3 @mentions); never re-light the reference face or subject material inconsistently."
        ),
    },
    "sora": {
        "display_name": "OpenAI Sora Plus (sora-driver.js)",
        "video_mode": "continuous-beat-take",
        "rule_vi": (
            "Mô phỏng vận chuyển ánh sáng vật lý liên tục khi nhân vật hoặc máy quay di chuyển: suy giảm sáng theo "
            "khoảng cách thực, ánh phản xạ thật từ mặt bàn lên cằm và chuyển nét bóng mượt theo quỹ đạo."
        ),
        "rule_en": (
            "Simulate continuous physical light transport as subject or camera moves: true inverse-square falloff, "
            "authentic upward bounce from tabletop onto chin/props, and physically coherent shadow motion."
        ),
    },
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
    in_universal = x1 >= 54 and x2 <= 884 and y1 >= 250 and y2 <= 1545
    return {
        "rect": {"x": x1, "y": y1, "width": float(width), "height": float(height), "x2": x2, "y2": y2},
        "valid": len(violations) == 0,
        "inside_universal_safe_box": in_universal,
        "violations": violations,
    }


def parse_overlay_rect_arg(raw: str) -> tuple[float, float, float, float]:
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 4:
        raise ValueError(f"--overlay-rect phải có dạng X,Y,W,H (đang nhận: '{raw}')")
    try:
        vals = tuple(float(p) for p in parts)
    except ValueError as exc:
        raise ValueError(f"--overlay-rect chứa giá trị không phải số: '{raw}'") from exc
    return vals  # type: ignore[return-value]


def validate_final_filename(filename: str) -> dict:
    """Validate Full Studio naming rule: '<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4'."""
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
        raise ValueError("Cần đầy đủ 'brand' và 'title_vi' để lập tên tệp chuẩn bàn giao.")
    base_name = f"{date_yymmdd} {brand_clean} {title_clean} final.mp4"
    check = validate_final_filename(base_name)
    if not check["valid"]:
        raise ValueError(f"Tên tệp Final không đạt chuẩn ({base_name}): {'; '.join(check['errors'])}")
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


def resolve_lighting_key(lighting_key: str | None, subject_type: str) -> tuple[str, str]:
    """Resolve user lighting key or 'auto' into one of the 18 canonical setup IDs."""
    if subject_type not in SUBJECT_TYPES:
        raise ValueError(f"--subject-type phải là một trong: {', '.join(SUBJECT_TYPES)}")
    if lighting_key is None or not str(lighting_key).strip() or str(lighting_key).strip().lower() == "auto":
        default_id = SUBJECT_DEFAULT_LIGHTING[subject_type]
        return default_id, f"auto:{subject_type}"
    raw = str(lighting_key).strip().lower()
    canonical = LIGHTING_ALIASES.get(raw)
    if not canonical:
        available = ", ".join(LIGHTING_LIBRARY.keys())
        raise ValueError(f"Không tìm thấy sơ đồ ánh sáng '{lighting_key}'. Chọn một trong 18 sơ đồ: {available}")
    return canonical, f"explicit:{lighting_key}"


def build_negative_lighting_lock(packaging_allowed: bool, zero_bling: bool) -> dict[str, str]:
    vi_parts = [
        "không nhấp nháy đèn",
        "không tự đổi cân bằng trắng",
        "không cháy lốp vùng da hay áo trắng",
        "không bóng chồng nhiều lớp giả tạo",
    ]
    en_parts = [
        "no lighting flicker",
        "no auto white-balance drift",
        "no blown-out skin or white coat highlights",
        "no unnatural multiple cross-shadows",
    ]
    if not packaging_allowed:
        vi_parts.insert(0, "không hộp, chai, lọ, hũ, tuýp, gói sản phẩm, bao bì hay nhãn tự sinh trên bàn")
        en_parts.insert(0, "no boxes, bottles, jars, tubes, sachets, commercial packaging or labels on tabletop")
    else:
        vi_parts.insert(0, "không lóa chói làm mất chữ nhãn hay đổi màu tệp SP_*_CUTOUT.png đính kèm")
        en_parts.insert(0, "no glare washing out label print or altering colours of attached SP_*_CUTOUT.png")
    if zero_bling:
        vi_parts.append("0% Bling, không hạt lấp lánh, không kim tuyến, không bụi vàng, không ngôi sao, không lens flare")
        en_parts.append("0% Bling, no glitter, no sparkles, no shimmer, no gold dust, no starbursts, no lens flares")
    return {"vi": ", ".join(vi_parts), "en": ", ".join(en_parts)}


def _compile_engine_aspect_lock(
    *,
    setup: dict,
    subject_meta: dict,
    engine: str,
    aspect: str,
    brand: str,
    zero_bling: bool,
    sku_gate: dict,
    note_clean: str,
) -> dict:
    """Compile bilingual Vietnamese–English lighting lock block for one engine and aspect ratio."""
    engine_meta = ENGINE_LIGHTING_CONTRACTS[engine]
    frame_meta = FRAMES[aspect]
    tp = setup["three_point"]
    kelvin = setup["kelvin_map"]

    vi_lines = [
        f"[KHÓA ÁNH SÁNG V21 · {setup['id']} · {aspect} · {engine_meta['display_name']} · {brand}]",
        f"SƠ ĐỒ 3 ĐIỂM ({setup['name_vi']} | Tỷ lệ tương phản {setup['contrast_ratio']}):",
        f"- Key Light ({kelvin['key']}K): {tp['key']['vi']}",
        f"- Fill Light ({kelvin['fill']}K): {tp['fill']['vi']}",
        f"- Rim / Back ({kelvin['rim']}K): {tp['rim']['vi']}",
        f"- Practicals & Suy giảm sáng: {setup['practicals']['vi']} {setup['falloff_physics']['vi']}",
        f"CHỦ THỂ ({subject_meta['label_vi']}): {subject_meta['guidance_vi']}",
        f"KHUNG HÌNH {aspect}: {frame_meta['lighting_framing_vi']}",
        f"NGUYÊN TẮC ENGINE ({engine}): {engine_meta['rule_vi']}",
    ]
    en_lines = [
        f"[LIGHTING LOCK V21 · {setup['id']} · {aspect} · {engine_meta['display_name']} · {brand}]",
        f"3-POINT SETUP ({setup['name_en']} | Contrast Ratio {setup['contrast_ratio']}):",
        f"- Key Light ({kelvin['key']}K): {tp['key']['en']}",
        f"- Fill Light ({kelvin['fill']}K): {tp['fill']['en']}",
        f"- Rim / Back ({kelvin['rim']}K): {tp['rim']['en']}",
        f"- Practicals & Falloff: {setup['practicals']['en']} {setup['falloff_physics']['en']}",
        f"SUBJECT FIT ({subject_meta['label_en']}): {subject_meta['guidance_en']}",
        f"FRAMING {aspect}: {frame_meta['lighting_framing_en']}",
        f"ENGINE CONTRACT ({engine}): {engine_meta['rule_en']}",
    ]

    if note_clean:
        vi_lines.append(f"GHI CHÚ ĐẠO DIỄN: {note_clean}.")
    if sku_gate["packaging_allowed"]:
        vi_lines.append(f"KHÓA SKU THẬT: {SKU_ATTACHED_LOCK_VI}")
        en_lines.append(f"SKU LOCK: {SKU_ATTACHED_LOCK_EN}")
    else:
        vi_lines.append(f"KHÓA BỀ MẶT SẠCH: {CLEAN_TABLE_LOCK_VI}")
        en_lines.append(f"CLEAN TABLETOP LOCK: {CLEAN_TABLE_LOCK_EN}")

    if zero_bling:
        vi_lines.append(
            f"CHUẨN AVPM (0% BLING): {setup['avpm_matte_override']['vi']} "
            "Bắt buộc bề mặt lì sạch tự nhiên, sắc da trung thực, tuyệt đối 0% hiệu ứng lấp lánh hay loá giả."
        )
        en_lines.append(
            f"AVPM 0% BLING STANDARD: {setup['avpm_matte_override']['en']} "
            "Enforce clean matte natural illumination, authentic skin tones, and zero artificial optical embellishments."
        )

    vi_text = "\n".join(vi_lines)
    en_text = "\n".join(en_lines)

    scrubbed_terms: list[str] = []
    if not sku_gate["packaging_allowed"]:
        # Only custom note could accidentally contain packaging terms, verify strictly
        pkg_vi = packaging_hits(vi_text)
        pkg_en = packaging_hits(en_text)
        if pkg_vi or pkg_en:
            raise RuntimeError(f"Rò rỉ từ vựng bao bì khi khóa bàn trống ({setup['id']}): vi={pkg_vi}, en={pkg_en}")

    if zero_bling:
        vi_text, bv = scrub_pattern_terms(vi_text, BLING_RE)
        en_text, be = scrub_pattern_terms(en_text, BLING_RE)
        scrubbed_terms = sorted(set(bv + be))
        bleaks_vi = bling_hits(vi_text)
        bleaks_en = bling_hits(en_text)
        if bleaks_vi or bleaks_en:
            raise RuntimeError(f"Vi phạm 0% Bling cho AVPM ({setup['id']}): vi={bleaks_vi}, en={bleaks_en}")

    return {
        "engine": engine,
        "video_mode": engine_meta["video_mode"],
        "aspect": aspect,
        "vi": vi_text,
        "en": en_text,
        "scrubbed_bling_terms": scrubbed_terms,
    }


def compile_lighting_manifest(
    *,
    lighting_key: str | None = "auto",
    subject_type: str = "pharmacist",
    brand: str = "HTPM",
    engine: str = "all",
    aspect: str = "both",
    title_vi: str | None = None,
    date_yymmdd: str = "261129",
    sku_ref: str | None = None,
    director_note_vi: str = "",
    overlay_rects_9x16: list[tuple[float, float, float, float]] | None = None,
    base_dir: Path | None = None,
    strict_sku: bool = False,
    strict_safe_zone: bool = False,
) -> dict:
    """Compile a full physical 3-point lighting setup manifest for Gemini Pro / Flow / Sora."""
    if engine not in ENGINE_CLI_CHOICES:
        raise ValueError(f"--engine phải là một trong: {', '.join(ENGINE_CLI_CHOICES)}")
    if aspect not in ASPECT_CHOICES:
        raise ValueError(f"--aspect phải là một trong: {', '.join(ASPECT_CHOICES)}")
    brand_clean = " ".join(str(brand or "HTPM").split())
    if not brand_clean:
        raise ValueError("--brand không được để trống")

    canonical_key, key_resolution = resolve_lighting_key(lighting_key, subject_type)
    setup = LIGHTING_LIBRARY[canonical_key]
    subject_meta = SUBJECT_PROFILES[subject_type]
    zero_bling = is_avpm_brand(brand_clean)

    base = (base_dir or Path.cwd()).resolve()
    sku_gate = validate_sp_cutout_sku(sku_ref, base)
    if strict_sku and sku_ref is not None and not sku_gate["packaging_allowed"]:
        raise ValueError(sku_gate["reason"])

    note_clean = " ".join(str(director_note_vi or "").split())
    sanitized_pkg_hits: list[str] = []
    if not sku_gate["packaging_allowed"] and note_clean:
        hits = packaging_hits(note_clean)
        if hits and strict_sku:
            raise ValueError(
                f"Phát hiện từ vựng bao bì {hits} trong ghi chú khi không có SKU_REF hợp lệ (SP_*_CUTOUT.png)"
            )
        note_clean, scrubbed_note_pkg = scrub_pattern_terms(note_clean, PACKAGING_RE)
        sanitized_pkg_hits = sorted(set(hits + scrubbed_note_pkg))

    scrubbed_note_bling: list[str] = []
    if zero_bling and note_clean:
        note_clean, scrubbed_note_bling = scrub_pattern_terms(note_clean, BLING_RE)

    sku_gate = dict(sku_gate, sanitized_packaging_hits=sanitized_pkg_hits)

    overlay_checks: list[dict] = []
    safe_zone_violations: list[dict] = []
    for idx, (ox, oy, ow, oh) in enumerate(overlay_rects_9x16 or (), start=1):
        chk = validate_overlay_rect_9x16(ox, oy, ow, oh)
        chk["label"] = f"overlay_{idx}"
        overlay_checks.append(chk)
        if not chk["valid"]:
            safe_zone_violations.append(chk)
            if strict_safe_zone:
                raise ValueError(f"Vùng overlay '{chk['label']}' chạm 5 Vùng Đen Cấm 9:16: {chk['violations']}")

    effective_title_vi = " ".join((title_vi or f"ánh sáng {setup['id']} {subject_type.replace('_', ' ')}").split())
    delivery_plan = build_delivery_filenames(brand_clean, effective_title_vi, date_yymmdd, aspect=aspect)

    selected_engines = ENGINES if engine == "all" else (engine,)
    selected_aspects = ("9:16", "16:9") if aspect == "both" else (aspect,)

    compiled_by_aspect: dict[str, dict] = {}
    all_scrubbed_bling = list(scrubbed_note_bling)

    for ratio in selected_aspects:
        delivery_key = FRAMES[ratio]["delivery_key"]
        engine_blocks: dict[str, dict] = {}
        for eng in selected_engines:
            block = _compile_engine_aspect_lock(
                setup=setup,
                subject_meta=subject_meta,
                engine=eng,
                aspect=ratio,
                brand=brand_clean,
                zero_bling=zero_bling,
                sku_gate=sku_gate,
                note_clean=note_clean,
            )
            all_scrubbed_bling.extend(block["scrubbed_bling_terms"])
            engine_blocks[eng] = block

        aspect_entry = {
            **delivery_plan[delivery_key],
            "lighting_locks_by_engine": engine_blocks,
        }
        if ratio == "9:16":
            aspect_entry["overlay_safe_zone"] = VERTICAL_9X16_SAFE_ZONE
            if overlay_checks:
                aspect_entry["overlay_region_checks"] = overlay_checks
        compiled_by_aspect[delivery_key] = aspect_entry

    negative_lock = build_negative_lighting_lock(sku_gate["packaging_allowed"], zero_bling)
    refs = {"SKU_REF": sku_gate["path"]} if sku_gate["packaging_allowed"] else {}

    return {
        "version": VERSION,
        "lighting_key": setup["id"],
        "lighting_resolution": key_resolution,
        "subject_type": subject_type,
        "subject_profile": subject_meta,
        "brand": brand_clean,
        "zero_bling_enforced": zero_bling,
        "setup_specification": copy.deepcopy(setup),
        "requires_sku_attachment": sku_gate["packaging_allowed"],
        "refs": refs,
        "sku_gate": sku_gate,
        "negative_lighting_lock": negative_lock,
        "deliveries": compiled_by_aspect,
        "audits": {
            "library_setup_count": len(LIGHTING_LIBRARY),
            "subject_recommended_match": subject_type in setup["recommended_subjects"],
            "avpm_zero_bling_active": zero_bling,
            "avpm_scrubbed_bling_terms": sorted(set(all_scrubbed_bling)),
            "clean_table_locked": sku_gate["clean_table_locked"],
            "safe_zone_9x16_violations": safe_zone_violations,
        },
    }


def list_lighting_setups() -> list[dict]:
    """Return compact metadata table for all 18 library lighting setups."""
    return [
        {
            "id": setup["id"],
            "name_vi": setup["name_vi"],
            "name_en": setup["name_en"],
            "category": setup["category"],
            "contrast_ratio": setup["contrast_ratio"],
            "kelvin_map": setup["kelvin_map"],
            "recommended_subjects": setup["recommended_subjects"],
        }
        for setup in LIGHTING_LIBRARY.values()
    ]


def write_atomic_json(target: Path, payload: dict) -> None:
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
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        tmp_path.replace(target)
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "V21 Golden Hour & Studio 3-Point Lighting Setup Library — biên dịch 18 sơ đồ ánh sáng vật lý "
            "thành khối khóa ánh sáng song ngữ Việt–Anh cho Gemini Web Pro, Google Flow và OpenAI Sora."
        )
    )
    parser.add_argument(
        "--lighting-key",
        default="auto",
        help="Khóa sơ đồ ánh sáng trong thư viện 18 sơ đồ (hoặc 'auto' theo --subject-type)",
    )
    parser.add_argument(
        "--subject-type",
        choices=SUBJECT_TYPES,
        default="pharmacist",
        help="Ngữ cảnh chủ thể (pharmacist | family_drama | product_macro | clinic_interior)",
    )
    parser.add_argument("--brand", default="HTPM", help="Nhãn hàng (AVPM / An Vượng Pharma kích hoạt 0% Bling)")
    parser.add_argument("--engine", choices=ENGINE_CLI_CHOICES, default="all", help="Đích engine (all | gemini-pro | flow | sora)")
    parser.add_argument("--aspect", choices=ASPECT_CHOICES, default="both", help="Tỷ lệ khung hình (both | 9:16 | 16:9)")
    parser.add_argument("--title-vi", default=None, help="Tên nội dung tiếng Việt cho chuẩn tên file final.mp4")
    parser.add_argument("--date-yymmdd", default="261129", help="Ngày YYMMDD cho chuẩn tên bàn giao")
    parser.add_argument("--sku-ref", default=None, help="Đường dẫn ảnh sản phẩm tách nền SP_*_CUTOUT.png (nếu có)")
    parser.add_argument("--director-note-vi", default="", help="Ghi chú đạo diễn bổ sung tiếng Việt")
    parser.add_argument(
        "--overlay-rect",
        action="append",
        default=[],
        help="Kiểm tra hộp overlay 9:16 dạng X,Y,W,H theo 5 Vùng Đen Cấm (có thể lặp nhiều lần)",
    )
    parser.add_argument("--out-lighting-json", type=Path, default=None, help="Tệp JSON đầu ra chứa khối khóa ánh sáng")
    parser.add_argument("--strict-sku", action="store_true", help="Báo lỗi mã 2 nếu bao bì thiếu SP_*_CUTOUT.png")
    parser.add_argument("--strict-safe-zone", action="store_true", help="Báo lỗi mã 2 nếu overlay chạm 5 Vùng Đen Cấm 9:16")
    parser.add_argument("--list-setups", action="store_true", help="Liệt kê toàn bộ 18 sơ đồ ánh sáng trong thư viện")
    parser.add_argument("--self-test", action="store_true", help="Chạy bộ 18 ca kiểm thử V21 tích hợp")
    args = parser.parse_args(argv)

    if args.self_test:
        if args.out_lighting_json is not None:
            parser.error("--self-test chạy độc lập, không truyền kèm --out-lighting-json")
        return run_self_tests()

    if args.list_setups:
        print(json.dumps({"version": VERSION, "total": len(LIGHTING_LIBRARY), "setups": list_lighting_setups()}, ensure_ascii=False, indent=2))
        return 0

    try:
        parsed_rects = [parse_overlay_rect_arg(r) for r in args.overlay_rect]
        manifest = compile_lighting_manifest(
            lighting_key=args.lighting_key,
            subject_type=args.subject_type,
            brand=args.brand,
            engine=args.engine,
            aspect=args.aspect,
            title_vi=args.title_vi,
            date_yymmdd=args.date_yymmdd,
            sku_ref=args.sku_ref,
            director_note_vi=args.director_note_vi,
            overlay_rects_9x16=parsed_rects,
            base_dir=Path.cwd(),
            strict_sku=args.strict_sku,
            strict_safe_zone=args.strict_safe_zone,
        )
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"LỖI THƯ VIỆN ÁNH SÁNG V21: {exc}", file=sys.stderr)
        return 2

    if args.out_lighting_json is not None:
        target = args.out_lighting_json.resolve()
        if not target.parent.is_dir():
            print(f"LỖI THƯ VIỆN ÁNH SÁNG V21: Thư mục cha chưa tồn tại: {target.parent}", file=sys.stderr)
            return 2
        if manifest["requires_sku_attachment"] and target == Path(manifest["refs"]["SKU_REF"]).resolve():
            print("LỖI THƯ VIỆN ÁNH SÁNG V21: --out-lighting-json không được ghi đè ảnh SKU_REF", file=sys.stderr)
            return 2
        write_atomic_json(target, manifest)
        print(
            f"OK V21 · lighting={manifest['lighting_key']} · subject={manifest['subject_type']} · "
            f"brand={manifest['brand']} · zero_bling={manifest['zero_bling_enforced']} · {target}"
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


class V21LightingLibraryTests(unittest.TestCase):
    def setUp(self):
        skill_dir = Path(__file__).resolve().parents[1]
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory(dir=skill_dir, prefix=".v21-selftest-")))
        self.valid_sku = self.tmp / "SP_LT_PLUS_CUTOUT.png"
        self.valid_sku.write_bytes(_build_minimal_png(width=8, height=8, rgba=True))
        self.opaque_sku = self.tmp / "SP_OPAQUE_CUTOUT.png"
        self.opaque_sku.write_bytes(_build_minimal_png(width=8, height=8, rgba=False))
        self.bad_name_sku = self.tmp / "lt_plus.png"
        self.bad_name_sku.write_bytes(_build_minimal_png(width=8, height=8, rgba=True))
        self.corrupt_sku = self.tmp / "SP_CORRUPT_CUTOUT.png"
        self.corrupt_sku.write_text("không phải tệp png", encoding="utf-8")

    def test_01_library_has_exact_18_complete_three_point_setups(self):
        setups = list_lighting_setups()
        self.assertEqual(len(setups), 18)
        ids = [s["id"] for s in setups]
        self.assertEqual(len(set(ids)), 18)
        for key, spec in LIGHTING_LIBRARY.items():
            self.assertEqual(spec["id"], key)
            for point in ("key", "fill", "rim"):
                self.assertTrue(spec["three_point"][point]["vi"])
                self.assertTrue(spec["three_point"][point]["en"])
                self.assertGreater(spec["three_point"][point]["kelvin"], 1500)
            self.assertTrue(set(spec["recommended_subjects"]).issubset(set(SUBJECT_TYPES)))

    def test_02_rembrandt_three_point_physics_and_bilingual_locks(self):
        m = compile_lighting_manifest(lighting_key="rembrandt", subject_type="family_drama", brand="K4 Studio")
        spec = m["setup_specification"]
        self.assertEqual(spec["contrast_ratio"], "4:1")
        self.assertEqual(spec["kelvin_map"], {"key": 4600, "fill": 4800, "rim": 3400})
        block = m["deliveries"]["9:16"]["lighting_locks_by_engine"]["flow"]
        self.assertIn("45°", block["vi"])
        self.assertIn("4:1", block["vi"])
        self.assertIn("cheek triangle", block["en"])
        self.assertIn("videoMode=reference", block["en"])

    def test_03_butterfly_high_key_beauty_and_pharmacist_guidance(self):
        m = compile_lighting_manifest(lighting_key="butterfly-high-key", subject_type="pharmacist", brand="HTPM")
        spec = m["setup_specification"]
        self.assertEqual(spec["contrast_ratio"], "1.5:1")
        block = m["deliveries"]["9:16"]["lighting_locks_by_engine"]["gemini-pro"]
        self.assertIn("Clamshell", block["vi"])
        self.assertIn("clamshell", block["en"])
        self.assertIn("blouse", block["vi"])
        self.assertIn("white lab coat", block["en"])

    def test_04_warm_window_practicals_physics(self):
        m = compile_lighting_manifest(lighting_key="warm-window-practicals", subject_type="family_drama", brand="HTPM")
        spec = m["setup_specification"]
        self.assertEqual(spec["contrast_ratio"], "3:1")
        self.assertEqual(spec["kelvin_map"]["key"], 4500)
        self.assertEqual(spec["kelvin_map"]["rim"], 2700)
        block = m["deliveries"]["Ngang\\16:9"]["lighting_locks_by_engine"]["sora"]
        self.assertIn("rèm voan", block["vi"])
        self.assertIn("2700K", block["en"])
        self.assertIn("inverse-square falloff", block["en"])

    def test_05_all_18_setups_compile_across_all_subjects_and_engines(self):
        for lighting_key in LIGHTING_LIBRARY:
            for subject_type in SUBJECT_TYPES:
                m = compile_lighting_manifest(lighting_key=lighting_key, subject_type=subject_type, brand="HTPM")
                for ratio in ("9:16", "Ngang\\16:9"):
                    locks = m["deliveries"][ratio]["lighting_locks_by_engine"]
                    self.assertEqual(set(locks.keys()), set(ENGINES))
                    for eng in ENGINES:
                        self.assertIn(lighting_key, locks[eng]["vi"])
                        self.assertIn(lighting_key, locks[eng]["en"])

    def test_06_auto_lighting_resolution_per_subject_type(self):
        expected = {
            "pharmacist": "loop-soft-pharmacist",
            "family_drama": "warm-window-practicals",
            "product_macro": "macro-specular-strip-diffusion",
            "clinic_interior": "broad-editorial-clinic",
        }
        for subj, exp_key in expected.items():
            m = compile_lighting_manifest(lighting_key="auto", subject_type=subj, brand="HTPM")
            self.assertEqual(m["lighting_key"], exp_key)
            self.assertTrue(m["audits"]["subject_recommended_match"])

    def test_07_aliases_accepted_and_invalid_key_or_subject_rejected(self):
        m = compile_lighting_manifest(lighting_key="butterfly", subject_type="pharmacist")
        self.assertEqual(m["lighting_key"], "butterfly-high-key")
        m2 = compile_lighting_manifest(lighting_key="golden-hour", subject_type="family_drama")
        self.assertEqual(m2["lighting_key"], "golden-hour-backlight-haze")
        with self.assertRaisesRegex(ValueError, "Không tìm thấy sơ đồ ánh sáng"):
            compile_lighting_manifest(lighting_key="nonexistent-key", subject_type="pharmacist")
        with self.assertRaisesRegex(ValueError, "--subject-type"):
            compile_lighting_manifest(lighting_key="rembrandt", subject_type="invalid_subject")

    def test_08_engine_specific_differentiation_gemini_flow_sora(self):
        m = compile_lighting_manifest(lighting_key="golden-hour-side-window", subject_type="family_drama", brand="HTPM")
        locks = m["deliveries"]["9:16"]["lighting_locks_by_engine"]
        self.assertEqual(locks["gemini-pro"]["video_mode"], "single-take-prompt")
        self.assertEqual(locks["flow"]["video_mode"], "reference")
        self.assertEqual(locks["sora"]["video_mode"], "continuous-beat-take")
        self.assertNotEqual(locks["gemini-pro"]["en"], locks["flow"]["en"])
        self.assertNotEqual(locks["flow"]["en"], locks["sora"]["en"])
        self.assertIn("Ingredients", locks["flow"]["en"])
        self.assertIn("single take", locks["gemini-pro"]["en"])
        self.assertIn("light transport", locks["sora"]["en"])

    def test_09_dual_aspect_split_9x16_and_ngang_16x9(self):
        m = compile_lighting_manifest(
            lighting_key="broad-editorial-clinic",
            subject_type="clinic_interior",
            brand="Việt Hàn",
            title_vi="không gian phòng khám hiện đại",
            date_yymmdd="261129",
        )
        v = m["deliveries"]["9:16"]
        h = m["deliveries"]["Ngang\\16:9"]
        self.assertEqual((v["width"], v["height"], v["folder"]), (1080, 1920, "."))
        self.assertEqual((h["width"], h["height"], h["folder"]), (1920, 1080, "Ngang"))
        self.assertEqual(v["relative_path"], "261129 Việt Hàn không gian phòng khám hiện đại final.mp4")
        self.assertEqual(h["relative_path"], "Ngang\\261129 Việt Hàn không gian phòng khám hiện đại final.mp4")
        self.assertEqual(v["overlay_safe_zone"]["universal_safe_rect"], {"min_x": 54, "max_x": 884, "min_y": 250, "max_y": 1545})
        self.assertNotIn("overlay_safe_zone", h)
        self.assertNotEqual(v["lighting_locks_by_engine"]["flow"]["vi"], h["lighting_locks_by_engine"]["flow"]["vi"])

    def test_10_avpm_zero_bling_enforced_across_all_18_setups(self):
        for avpm_brand in ("AVPM", "An Vượng Pharma"):
            for lighting_key in LIGHTING_LIBRARY:
                m = compile_lighting_manifest(
                    lighting_key=lighting_key,
                    subject_type="pharmacist",
                    brand=avpm_brand,
                    director_note_vi="Thêm lấp lánh bụi vàng, kim tuyến và lens flare lóe sáng sau đầu",
                )
                self.assertTrue(m["zero_bling_enforced"])
                self.assertIn("0% Bling", m["negative_lighting_lock"]["vi"])
                self.assertIn("0% Bling", m["negative_lighting_lock"]["en"])
                for ratio in ("9:16", "Ngang\\16:9"):
                    for eng in ENGINES:
                        blk = m["deliveries"][ratio]["lighting_locks_by_engine"][eng]
                        self.assertEqual(bling_hits(blk["vi"]), [])
                        self.assertEqual(bling_hits(blk["en"]), [])

    def test_11_non_avpm_brand_keeps_zero_bling_off(self):
        m = compile_lighting_manifest(
            lighting_key="golden-hour-backlight-haze",
            subject_type="family_drama",
            brand="HTPM",
        )
        self.assertFalse(m["zero_bling_enforced"])
        self.assertNotIn("0% Bling", m["negative_lighting_lock"]["en"])
        self.assertNotIn("CHUẨN AVPM", m["deliveries"]["9:16"]["lighting_locks_by_engine"]["flow"]["vi"])

    def test_12_clean_table_lock_without_sku_and_packaging_scrub(self):
        m = compile_lighting_manifest(
            lighting_key="macro-specular-strip-diffusion",
            subject_type="product_macro",
            brand="HTPM",
            director_note_vi="Chiếu sáng cạnh hộp sản phẩm và lọ kem trên bàn gỗ",
            base_dir=self.tmp,
        )
        self.assertFalse(m["requires_sku_attachment"])
        self.assertTrue(m["sku_gate"]["clean_table_locked"])
        self.assertEqual(m["refs"], {})
        self.assertGreaterEqual(len(m["sku_gate"]["sanitized_packaging_hits"]), 2)
        blk = m["deliveries"]["9:16"]["lighting_locks_by_engine"]["flow"]
        self.assertIn("mặt bàn trống gọn gàng", blk["vi"])
        self.assertIn("clean, uncluttered empty tabletop", blk["en"])
        self.assertEqual(packaging_hits(blk["vi"]), [])
        self.assertEqual(packaging_hits(blk["en"]), [])

        with self.assertRaisesRegex(ValueError, "từ vựng bao bì"):
            compile_lighting_manifest(
                lighting_key="macro-specular-strip-diffusion",
                subject_type="product_macro",
                director_note_vi="Đặt chai serum lên bàn",
                base_dir=self.tmp,
                strict_sku=True,
            )

    def test_13_vietnamese_homophones_preserved_without_false_positive(self):
        note = "Bác sĩ phối hợp bình tĩnh trong phòng họp giới thiệu gói khám sức khỏe"
        m = compile_lighting_manifest(
            lighting_key="loop-soft-pharmacist",
            subject_type="pharmacist",
            brand="HTPM",
            director_note_vi=note,
            base_dir=self.tmp,
        )
        self.assertEqual(m["sku_gate"]["sanitized_packaging_hits"], [])
        vi_txt = m["deliveries"]["9:16"]["lighting_locks_by_engine"]["gemini-pro"]["vi"]
        self.assertIn("phòng họp", vi_txt)
        self.assertIn("bình tĩnh", vi_txt)
        self.assertIn("gói khám", vi_txt)

    def test_14_valid_sp_cutout_png_unlocks_sku_and_rejects_bad_skus(self):
        m = compile_lighting_manifest(
            lighting_key="macro-specular-strip-diffusion",
            subject_type="product_macro",
            brand="HTPM",
            sku_ref=self.valid_sku.name,
            base_dir=self.tmp,
        )
        self.assertTrue(m["requires_sku_attachment"])
        self.assertEqual(m["sku_gate"]["status"], "accepted")
        self.assertEqual(m["refs"]["SKU_REF"], str(self.valid_sku.resolve()))
        blk = m["deliveries"]["9:16"]["lighting_locks_by_engine"]["flow"]
        self.assertIn("SP_*_CUTOUT.png", blk["vi"])
        self.assertNotIn("mặt bàn trống gọn gàng", blk["vi"])

        bad_refs = [
            self.bad_name_sku.name,
            self.opaque_sku.name,
            self.corrupt_sku.name,
            "SP_MISSING_CUTOUT.png",
            "https://example.invalid/SP_WEB_CUTOUT.png",
        ]
        for ref in bad_refs:
            with self.subTest(sku_ref=ref):
                fb = compile_lighting_manifest(
                    lighting_key="macro-raking-texture-side",
                    subject_type="product_macro",
                    sku_ref=ref,
                    base_dir=self.tmp,
                )
                self.assertEqual(fb["sku_gate"]["status"], "rejected_clean_table_fallback")
                self.assertFalse(fb["requires_sku_attachment"])
                self.assertEqual(fb["refs"], {})
                with self.assertRaises(ValueError):
                    compile_lighting_manifest(
                        lighting_key="macro-raking-texture-side",
                        subject_type="product_macro",
                        sku_ref=ref,
                        base_dir=self.tmp,
                        strict_sku=True,
                    )

    def test_15_five_forbidden_black_zones_9x16_validator(self):
        self.assertTrue(validate_overlay_rect_9x16(54, 250, 830, 1295)["inside_universal_safe_box"])
        self.assertTrue(validate_overlay_rect_9x16(54, 300, 960, 400)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(54, 200, 500, 200)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(54, 1400, 500, 200)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(20, 400, 500, 200)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(600, 300, 440, 200)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(400, 1000, 520, 200)["valid"])

        m_warn = compile_lighting_manifest(
            lighting_key="loop-soft-pharmacist",
            subject_type="pharmacist",
            overlay_rects_9x16=[(500, 1100, 450, 180)],
        )
        self.assertEqual(len(m_warn["audits"]["safe_zone_9x16_violations"]), 1)
        with self.assertRaisesRegex(ValueError, "Vùng Đen Cấm"):
            compile_lighting_manifest(
                lighting_key="loop-soft-pharmacist",
                subject_type="pharmacist",
                overlay_rects_9x16=[(500, 1100, 450, 180)],
                strict_safe_zone=True,
            )

    def test_16_final_filename_standard_validation(self):
        self.assertTrue(validate_final_filename("261129 HTPM 5 sản phẩm tuổi 25 final.mp4")["valid"])
        self.assertFalse(validate_final_filename("HTPM_5_SAN_PHAM_FINAL.mp4")["valid"])
        self.assertFalse(validate_final_filename("261399 HTPM ngày sai final.mp4")["valid"])
        self.assertFalse(validate_final_filename("261129 HTPM TOAN CHU HOA final.mp4")["valid"])
        with self.assertRaisesRegex(ValueError, "Tên tệp Final"):
            compile_lighting_manifest(
                lighting_key="rembrandt",
                subject_type="family_drama",
                brand="HTPM",
                title_vi="TOAN CHU HOA",
            )

    def test_17_cli_end_to_end_utf8_output_and_error_guards(self):
        out = self.tmp / "khóa ánh sáng V21.json"
        proc = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                str(Path(__file__).resolve()),
                "--lighting-key",
                "rembrandt",
                "--subject-type",
                "family_drama",
                "--brand",
                "AVPM",
                "--out-lighting-json",
                str(out),
            ],
            cwd=self.tmp,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["lighting_key"], "rembrandt")
        self.assertTrue(data["zero_bling_enforced"])
        self.assertIn("0% Bling", data["negative_lighting_lock"]["en"])

        # Refuse missing parent dir or overwriting valid SKU_REF
        bad1 = subprocess.run(
            [
                sys.executable, "-X", "utf8", str(Path(__file__).resolve()),
                "--lighting-key", "rembrandt", "--subject-type", "pharmacist",
                "--out-lighting-json", str(self.tmp / "no_such_dir" / "out.json"),
            ],
            cwd=self.tmp, capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(bad1.returncode, 2)

        bad2 = subprocess.run(
            [
                sys.executable, "-X", "utf8", str(Path(__file__).resolve()),
                "--lighting-key", "macro-specular-strip-diffusion", "--subject-type", "product_macro",
                "--sku-ref", self.valid_sku.name,
                "--out-lighting-json", str(self.valid_sku),
            ],
            cwd=self.tmp, capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(bad2.returncode, 2)

        # --list-setups prints 18 entries
        listed = subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--list-setups"],
            cwd=self.tmp, capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual(json.loads(listed.stdout)["total"], 18)

    def test_18_cp1252_console_encoding_resilience(self):
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "cp1252"
        env.pop("PYTHONUTF8", None)
        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--lighting-key",
                "warm-window-practicals",
                "--subject-type",
                "clinic_interior",
                "--brand",
                "Việt Hàn - Thiện Trang",
            ],
            cwd=self.tmp,
            env=env,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        parsed = json.loads(proc.stdout)
        self.assertEqual(parsed["lighting_key"], "warm-window-practicals")
        self.assertEqual(parsed["subject_type"], "clinic_interior")


def run_self_tests() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(V21LightingLibraryTests)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    if result.wasSuccessful():
        print("SELF_TEST_OK")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
