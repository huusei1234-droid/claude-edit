"""V25 Product Pour, Splash & Powder Physics Prompter for Sora, Google Flow & Gemini Web Pro.

Biên dịch mô phỏng vật lý hạt bột mịn, dòng nước ấm xoáy và giọt tinh chất chuẩn xác
Việt–Anh cho chuỗi 4 bước pha chế sản phẩm (`tear_stick`, `pour_powder`,
`pour_warm_water`, `stir_dissolve`) và biến thể giọt tinh chất (`serum_drop`),
đảm bảo toàn bộ chuẩn Full Studio V25:
  - Khóa cứng tệp ảnh tách nền thật `SP_*_CUTOUT.png` tại `SKU_REF` (đúng tên,
    chữ ký PNG + kênh Alpha); khi thiếu hoặc sai chuẩn, tự động khóa
    "mặt bàn trống gọn gàng" và quét sạch 100% từ vựng bao bì (0% hộp giả).
  - Cưỡng chế 0% Bling cho thương hiệu AVPM (An Vượng Pharma).
  - Kiểm tra 5 Vùng Đen Cấm 9:16 (1080×1920, vùng an toàn tuyệt đối X=54..884, Y=250..1545).
  - Tách 2 đầu ra độc lập: 9:16 (gốc) và Ngang\\16:9 với tên tệp bàn giao chuẩn
    "<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4".
"""

from __future__ import annotations

import argparse
import copy
import datetime
import json
import math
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


VERSION = "V25-product-pour-splash-powder-physics-prompter"
STEP_TYPES = ("tear_stick", "pour_powder", "pour_warm_water", "stir_dissolve", "serum_drop")
RITUALS = {
    "powder_4step": ("tear_stick", "pour_powder", "pour_warm_water", "stir_dissolve"),
    "elixir_serum_4step": ("tear_stick", "pour_warm_water", "serum_drop", "stir_dissolve"),
}
ENGINES = ("flow", "gemini-pro", "sora")
ENGINE_CLI_CHOICES = ("all", *ENGINES)
ASPECT_CHOICES = ("both", "9:16", "16:9")

SP_CUTOUT_NAME_RE = re.compile(r"^SP_[A-Za-z0-9][A-Za-z0-9_-]*_CUTOUT\.png$")
FINAL_FILENAME_RE = re.compile(r"^(?P<date>\d{6}) (?P<body1>.+?) final\.mp4$")
AVPM_BRAND_RE = re.compile(r"\b(?:avpm|an\s*vuong(?:\s*pharma)?|an\s*vượng(?:\s*pharma)?)\b", re.IGNORECASE)

# 5 Vùng Đen Cấm trên khung dọc 9:16 (1080×1920 TikTok × Reels Safe Zone)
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
        "safe_zone_note_vi": (
            "Khung dọc 9:16 (1080×1920) dàn riêng: giữ toàn bộ thao tác tay, miệng ly thủy tinh, cột bột rơi, "
            "tâm xoáy nước và giọt tinh chất nằm gọn trong vùng an toàn X=54..884, Y=250..1545; "
            "chừa thoáng đỉnh Y<248, đáy Y>1548 và cột nút tương tác phải-dưới X>884 ở Y>=860."
        ),
        "safe_zone_note_en": (
            "Dedicated 9:16 vertical frame (1080x1920): keep hands, glass rim, falling powder column, vortex core "
            "and droplet path strictly inside safe rectangle X=54..884, Y=250..1545, leaving clear "
            "margin above Y=248, below Y=1548, and left of X=884 across the lower-right column (Y>=860)."
        ),
    },
    "16:9": {
        "width": 1920,
        "height": 1080,
        "folder": "Ngang",
        "delivery_key": "Ngang\\16:9",
        "safe_zone_note_vi": (
            "Khung ngang 16:9 (1920×1080, xuất vào thư mục Ngang\\) dàn riêng: đặt ly pha chế và vùng thao tác ở "
            "giao điểm 1/3 chính, chừa khoảng thở ngang mượt mà bên đối diện cho bố cục chữ."
        ),
        "safe_zone_note_en": (
            "Dedicated 16:9 widescreen frame (1920x1080, delivered into Ngang\\): anchor the glass vessel and fluid "
            "action on a rule-of-thirds vertical axis while preserving clean horizontal breathing room on the opposite flank."
        ),
    },
}

ENGINE_CONTRACTS = {
    "flow": {
        "display_name": "Google Flow Veo (Thành phần / Ingredients)",
        "video_mode": "reference",
        "max_reference_ingredients": 3,
        "account_priority": ["capcutvid274@gmail.com", "hangndna@gmail.com"],
        "rule_vi": (
            "Chế độ Google Flow Thành phần (videoMode=reference, tối đa 3 @mention Ingredients, không dùng "
            "Khung hình đầu/cuối): giữ trục ánh sáng, độ nhớt dòng chảy và hình dáng thật xuyên suốt cú quay."
        ),
        "rule_en": (
            "Google Flow Ingredients mode (videoMode=reference, max 3 @mention reference ingredients, never start/end "
            "frame interpolation): preserve stable lighting cues, fluid viscosity and exact object geometry."
        ),
    },
    "gemini-pro": {
        "display_name": "Gemini Web Pro",
        "video_mode": "single-take-prompt",
        "max_reference_ingredients": 3,
        "allowed_durations": (5, 8),
        "rule_vi": (
            "Chế độ Gemini Web Pro: giữ đúng một hiện tượng vật lý liên tục và một quỹ đạo máy êm duy nhất "
            "từ đầu tới cuối cú, không cắt cảnh giữa chừng."
        ),
        "rule_en": (
            "Gemini Web Pro mode: commit to one unbroken physical phenomenon and one smooth camera path across the "
            "entire take with zero mid-clip jump cuts."
        ),
    },
    "sora": {
        "display_name": "OpenAI Sora Plus (sora-driver.js)",
        "video_mode": "continuous-beat-take",
        "max_reference_ingredients": 2,
        "allowed_durations": (5, 10),
        "rule_vi": (
            "Chế độ OpenAI Sora Plus: một cú máy liền mạch chia rõ 3 nhịp khởi phát → cao trào tiếp xúc chất liệu → "
            "hãm lắng tự nhiên theo đúng quán tính và trọng lực."
        ),
        "rule_en": (
            "OpenAI Sora Plus mode: one continuous take structured cleanly into onset → physical contact climax → "
            "damped gravitational settle with faithful surface tension and fluid momentum."
        ),
    },
}

CLEAN_TABLE_LOCK_PHRASE_VI = "mặt bàn trống gọn gàng"
CLEAN_TABLE_LOCK_VI = (
    "Khóa mặt bàn trống gọn gàng: chỉ ghi hình nguyên liệu thuần khiết cùng dụng cụ thủy tinh, gốm sứ đời thường "
    "phi thương mại; tuyệt đối chỉ có các vật thể tự nhiên đã mô tả, không chữ lạ tự sinh."
)
CLEAN_TABLE_LOCK_EN = (
    "Lock a clean, uncluttered empty tabletop: film only pure raw ingredients and plain non-commercial glass or "
    "ceramic tableware, depicting strictly the natural elements described with zero synthetic text."
)
SKU_ATTACHED_LOCK_VI = (
    "Khóa cứng 100% nhận diện theo tệp ảnh tách nền SP_*_CUTOUT.png đính kèm ở khóa SKU_REF; giữ nguyên tỷ lệ, "
    "màu sắc, mép đường cắt và từng ký tự nhãn gốc, tuyệt đối không biến dạng hay tự bịa thêm chữ mới."
)
SKU_ATTACHED_LOCK_EN = (
    "Strictly anchor 100% geometry, proportions, brand palette, edge seams and printed typography to the attached "
    "SP_*_CUTOUT.png asset at SKU_REF; prevent warping, hallucinated packaging or invented label text."
)

# Bộ quét từ vựng bao bì (giữ dấu tiếng Việt để không bắt nhầm 'phòng họp', 'bình tĩnh', 'gói khám')
PACKAGING_RE = re.compile(
    r"\b(?:"
    r"sku(?:[ _]ref)?|products?|packag(?:ing|es?)|boxes?|box|cartons?|bottles?|"
    r"jars?|vials?|sachets?|pouches?|tubes?|containers?|wrappers?|blisters?|"
    r"cans?|canisters?|labels?|logos?|packshots?|pack shots?|unbranded|unlabell?ed|"
    r"white rectangles?|white cuboids?|display packs?|retail packs?|stick(?:s| packs?)?|packets?|"
    r"hộp|hop|chai|lọ|lo dung|lo thuy tinh|hũ|hu|tuýp|típ kem|tuyp|lon nước|lon sữa|"
    r"bình đựng|bình xịt|bình thủy tinh|bình nhựa|bình thuốc|bình sữa|"
    r"bao bì|bao bi|gói bột|goi bot|gói nhỏ|goi nho|gói trà|gói thuốc|gói sản phẩm|gói stick|goi stick|"
    r"túi stick|tui stick|sản phẩm|san pham|nhãn mác|nhan mac|tem nhãn|tem nhan|nhãn sản phẩm|"
    r"túi đựng|tui dung|vỉ thuốc|vi thuoc|khối chữ nhật trắng|khoi chu nhat trang"
    r")\b",
    re.IGNORECASE,
)

# Bộ quét hiệu ứng Bling bị cấm tuyệt đối với AVPM (An Vượng Pharma — 0% Bling)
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


def _step_spec(
    *,
    step_id: str,
    title_vi: str,
    title_en: str,
    powder_order: int | None,
    size: str,
    lens_mm: int,
    aperture: str,
    dof_vi: str,
    dof_en: str,
    duration_seconds: float,
    capture_fps: int,
    camera_move_vi: str,
    camera_move_en: str,
    lighting_vi: str,
    lighting_en: str,
    kelvin: int,
    physics_vi: str,
    physics_en: str,
    scene_with_sku_vi: str,
    scene_with_sku_en: str,
    scene_clean_table_vi: str,
    scene_clean_table_en: str,
    continuity_start_vi: str,
    continuity_start_en: str,
    continuity_end_vi: str,
    continuity_end_en: str,
    framing_9x16_vi: str,
    framing_9x16_en: str,
    framing_16x9_vi: str,
    framing_16x9_en: str,
    avpm_matte_vi: str,
    avpm_matte_en: str,
) -> dict:
    return {
        "step_type": step_id,
        "title_vi": title_vi,
        "title_en": title_en,
        "powder_4step_order": powder_order,
        "shot_size": size,
        "lens_mm": lens_mm,
        "aperture": aperture,
        "dof_vi": dof_vi,
        "dof_en": dof_en,
        "duration_seconds": duration_seconds,
        "capture_fps": capture_fps,
        "camera_move_vi": camera_move_vi,
        "camera_move_en": camera_move_en,
        "lighting_vi": lighting_vi,
        "lighting_en": lighting_en,
        "kelvin": kelvin,
        "physics_vi": physics_vi,
        "physics_en": physics_en,
        "scene_with_sku_vi": scene_with_sku_vi,
        "scene_with_sku_en": scene_with_sku_en,
        "scene_clean_table_vi": scene_clean_table_vi,
        "scene_clean_table_en": scene_clean_table_en,
        "continuity_start_vi": continuity_start_vi,
        "continuity_start_en": continuity_start_en,
        "continuity_end_vi": continuity_end_vi,
        "continuity_end_en": continuity_end_en,
        "framing_9x16_vi": framing_9x16_vi,
        "framing_9x16_en": framing_9x16_en,
        "framing_16x9_vi": framing_16x9_vi,
        "framing_16x9_en": framing_16x9_en,
        "avpm_matte_vi": avpm_matte_vi,
        "avpm_matte_en": avpm_matte_en,
    }


STEP_SPECS: dict[str, dict] = {
    "tear_stick": _step_spec(
        step_id="tear_stick",
        title_vi="Bước 1: Xé mở mép chuẩn bị pha chế",
        title_en="Step 1: Clean Tear / Preparation Opening",
        powder_order=1,
        size="CU",
        lens_mm=85,
        aperture="f/2.0",
        dof_vi="Độ sâu trường ảnh 6–10cm khóa nét đầu ngón tay và mép trên vật chuẩn bị",
        dof_en="Shallow 6–10cm depth of field locked on fingertips and upper preparation edge",
        duration_seconds=2.0,
        capture_fps=120,
        camera_move_vi="Máy khóa khung trên chân đầu dầu, đẩy dolly tiến cực nhẹ 3cm theo nhịp xé",
        camera_move_en="Fluid-head tripod with subtle 3cm micro-dolly push matching the opening beat",
        lighting_vi="Ánh sáng cửa sổ tản mềm từ bên trái (4800K) kết hợp đèn tách cạnh nhẹ phía sau để lộ bụi bột mảnh trong không khí",
        lighting_en="Soft diffused window key from set left (4800K) paired with gentle rear edge separation revealing fine airborne dry dust",
        kelvin=4800,
        physics_vi=(
            "Lực kéo cắt của ngón cái và ngón trỏ tách mượt đường khía xé 15° không làm nhăn biến dạng thân; "
            "2–3 hạt {powder_vi} siêu mịn bám tĩnh điện khẽ lơ lửng 3–6mm ngay mép vừa mở rồi rơi nhẹ xuống theo trọng lực"
        ),
        physics_en=(
            "Measured thumb-and-forefinger shear peels the notched top seam along a clean 15° path without crumpling the main body; "
            "electrostatic cling holds a few micro-grains of {powder_en} in a 3–6mm air cushion before gravity pulls them softly downward"
        ),
        scene_with_sku_vi=(
            "Hai bàn tay da tự nhiên cầm thẳng gói stick sản phẩm thật theo ảnh SKU_REF phía trên miệng ly thủy tinh borosilicate "
            "trong suốt trên mặt bàn đá lì ấm; ngón tay xé gọn mép khía trên cùng trong khi toàn bộ mặt nhãn SKU_REF giữ phẳng sắc nét"
        ),
        scene_with_sku_en=(
            "Two natural-skinned hands hold the real stick sachet matching SKU_REF upright above a clear borosilicate glass on a matte warm stone counter; "
            "fingers tear cleanly across the top notch while the printed SKU_REF face stays crisp and undistorted"
        ),
        scene_clean_table_vi=(
            "Trên mặt bàn trống gọn gàng chất liệu đá mờ ấm, hai bàn tay tự nhiên cầm chiếc muỗng sứ trắng mộc đong phần {powder_vi} "
            "mịn vừa gạt phẳng mép, giữ ngay phía trên miệng ly thủy tinh borosilicate trong suốt"
        ),
        scene_clean_table_en=(
            "Over a clean, uncluttered empty tabletop of matte warm stone, natural hands poise a plain matte white ceramic spoon "
            "filled with levelled {powder_en} just above a clear borosilicate drinking glass"
        ),
        continuity_start_vi="Bàn tay giữ nguyên liệu ngay phía trên ly thủy tinh trống 8cm, mặt bàn tĩnh lặng",
        continuity_start_en="Hands hold the unopened preparation upright 8cm above the empty clear glass on a calm counter",
        continuity_end_vi="Mép mở hoàn tất nằm sẵn cách miệng ly thủy tinh 6cm chuẩn bị nghiêng đổ",
        continuity_end_en="Opened edge rests poised 6cm above the glass rim ready to tilt and pour",
        framing_9x16_vi="Đặt đôi tay và miệng ly thẳng trục dọc trung tâm (X=340..740, Y=460..1360) trong vùng an toàn 9:16",
        framing_9x16_en="Stack hands and clear glass vertically along center column (X=340..740, Y=460..1360) inside 9:16 safe zone",
        framing_16x9_vi="Đặt tay và ly ở trục 1/3 trái (X=520..920), chừa không gian bàn sạch thoáng bên phải",
        framing_16x9_en="Place hands and glass on the left-center third (X=520..920) with generous clean tabletop breathing room on the right",
        avpm_matte_vi="Bề mặt chất liệu lì sạch tự nhiên, ánh sáng mềm dịu, tuyệt đối không phản xạ gắt hay hạt sáng giả",
        avpm_matte_en="Clean matte surfaces under soft truthful illumination with zero harsh specular glare or synthetic dust dots",
    ),
    "pour_powder": _step_spec(
        step_id="pour_powder",
        title_vi="Bước 2: Đổ dòng hạt bột mịn & phá sức căng bề mặt",
        title_en="Step 2: Fine Powder Stream Fall & Surface Tension Plume",
        powder_order=2,
        size="ECU",
        lens_mm=100,
        aperture="f/2.8",
        dof_vi="Mặt phẳng nét Macro 1:1 siêu mỏng 3–5mm khóa đúng vào cột hạt bột rơi và đáy ly/mặt nước",
        dof_en="Razor-thin 3–5mm 1:1 macro focus plane locked on the falling powder column and landing surface",
        duration_seconds=1.5,
        capture_fps=240,
        camera_move_vi="Máy khóa cố định trên ray macro (0% rung) để đọc trọn từng hạt bột tách lớp ở 240fps",
        camera_move_en="Locked-off on a rigid macro rig (zero camera shake) to resolve crisp particle dispersion at 240fps",
        lighting_vi="Tấm tản sáng sau-nghiêng 45° (5200K) kết hợp đèn viền mềm bên trái làm nổi rõ khối mây hạt bột đang rơi",
        lighting_en="Rear-45° diffused panel (5200K) paired with soft set-left raking fill sculpting airborne powder density",
        kelvin=5200,
        physics_vi=(
            "Nghiêng góc 48° giải phóng dòng {powder_vi} nghiền siêu mịn (50–120 µm) rơi tự do theo gia tốc trọng lực 9.81 m/s²; "
            "rìa ngoài dòng bột tách thành quầng bụi khí động học êm mượt trong khi lõi dòng chạm đáy ly tạo gò bột góc nghỉ ~38° "
            "(hoặc phá vỡ sức căng màng nước kéo theo bọt khí li ti chìm thành mây đối lưu Rayleigh–Taylor cuộn xoắn)"
        ),
        physics_en=(
            "A 48° tilt discharges a cohesive stream of ultra-fine milled {powder_en} (50–120 µm) accelerating under gravity (9.81 m/s²); "
            "aerodynamic shear peels soft dry micro-plumes along the outer rim while the dense core settles into a natural ~38° cone "
            "(or dimples and breaks water surface tension, dragging micro-bubbles into rolling Rayleigh–Taylor sinking plumes)"
        ),
        scene_with_sku_vi=(
            "Đầu góc trên khung thấy phần miệng gói stick thật theo ảnh SKU_REF nghiêng 48° trút dòng {powder_vi} đều xuống lòng "
            "ly thủy tinh borosilicate trong suốt đặt trên bàn đá lì; giữ chính xác màu và đường cắt mép của SKU_REF"
        ),
        scene_with_sku_en=(
            "In the upper third, the open edge of the real SKU_REF stick tilts at 48°, pouring a steady ribbon of {powder_en} into "
            "the clear borosilicate glass resting on matte stone; keep SKU_REF colours and tear geometry unaltered"
        ),
        scene_clean_table_vi=(
            "Trên mặt bàn trống gọn gàng, muỗng sứ trắng mộc nghiêng 48° trút dòng {powder_vi} mịn chảy mượt như cát tơ "
            "xuống giữa lòng ly thủy tinh borosilicate trong suốt nền sáng dịu"
        ),
        scene_clean_table_en=(
            "Over a clean, uncluttered empty tabletop, a plain matte ceramic spoon tilts 48° to release a silky cascade of "
            "{powder_en} down into the center of a clear borosilicate glass against a softly diffused neutral backdrop"
        ),
        continuity_start_vi="Mép nghiêng 48° ở độ cao 6cm trên miệng ly, hạt bột đầu tiên bắt đầu tuôn ra",
        continuity_start_en="Tilted 48° spout sits 6cm above the glass rim as the first fine powder grains cascade out",
        continuity_end_vi="Phần {powder_vi} đã tụ gọn dưới đáy ly thủy tinh, bụi bột trong không khí lắng êm",
        continuity_end_en="Settled {powder_en} rests cleanly at the bottom of the glass as trailing dust settles softly",
        framing_9x16_vi="Dòng bột rơi chạy thẳng trục dọc chính giữa (X=380..700, Y=360..1460) an toàn tuyệt đối khỏi 5 vùng đen",
        framing_9x16_en="Align the vertical powder fall straight through center frame (X=380..700, Y=360..1460) clear of all 5 black zones",
        framing_16x9_vi="Khung ngang đặc tả đường rơi chéo nhẹ của dòng bột ở tâm trái, hậu cảnh mờ sâu sang phải",
        framing_16x9_en="Widescreen macro framing captures the diagonal powder ribbon on left-center with smooth depth falloff to the right",
        avpm_matte_vi="Hạt bột mịn mộc màu tự nhiên, không lấp lánh hạt kim loại hay hiệu ứng ánh sáng nhân tạo",
        avpm_matte_en="Natural matte organic powder texture with zero metallic sheen or artificial floating sparkles",
    ),
    "pour_warm_water": _step_spec(
        step_id="pour_warm_water",
        title_vi="Bước 3: Rót dòng nước ấm tạo xoáy đối lưu & hơi ấm",
        title_en="Step 3: Warm Water Laminar Pour & Thermal Swirl",
        powder_order=3,
        size="CU",
        lens_mm=100,
        aperture="f/2.8",
        dof_vi="Mặt phẳng nét 4–6mm đặt chuẩn lên dòng nước ấm chảy tiếp xúc thành ly và cuộn lớp bột phía dưới",
        dof_en="4–6mm macro focus plane pinned onto the incoming warm stream meeting the glass wall and lifting powder cloud",
        duration_seconds=2.5,
        capture_fps=120,
        camera_move_vi="Trượt ray macro cơ giới ngang cực êm 4cm từ thành ly vào tâm xoáy nước đang dâng",
        camera_move_en="Ultra-smooth 4cm motorized macro slider track panning gently toward the rising warm swirl core",
        lighting_vi="Bảng tản sáng phía sau (4600K) định hình đường cong khúc xạ dòng nước và làm nổi lọn hơi ấm chảy tầng bốc nhẹ",
        lighting_en="Warm-neutral rear diffusion panel (4600K) outlining clean liquid refraction and gentle laminar steam wisps",
        kelvin=4600,
        physics_vi=(
            "Dòng {liquid_vi} nhiệt độ {temp_c}°C rót từ vòi ấm cổ ngỗng lệch tâm 30° trượt dọc thành trong ly thủy tinh: "
            "dòng chảy tầng (laminar) thuôn gọn dần khi tăng tốc (bảo toàn lưu lượng A·v), gợn sóng Plateau–Rayleigh mảnh; "
            "tiếp tuyến đáy ly biến thành dòng xoáy tròn đẩy khối {powder_vi} bốc lên thành dải cuộn xoắn ốc, "
            "kèm {steam_vi} và độ khúc xạ tự nhiên IOR 1.333 qua thành thủy tinh"
        ),
        physics_en=(
            "A steady stream of {liquid_en} at {temp_c}°C pours from a slim gooseneck spout 30° off-center along the inner glass curve: "
            "an unbroken laminar arc tapers smoothly under gravity (continuity A·v=const) with subtle Plateau–Rayleigh micro-ripples; "
            "tangential entry initiates a smooth circular swirl lifting {powder_en} into ascending helical ribbons, accompanied by "
            "{steam_en} and realistic IOR 1.333 glass refraction"
        ),
        scene_with_sku_vi=(
            "Vòi ấm cổ ngỗng rót dòng {liquid_vi} {temp_c}°C vào ly thủy tinh chứa lớp {powder_vi} dưới đáy; "
            "sản phẩm thật theo ảnh SKU_REF đặt đứng vững gọn gàng phía sau bên trái ngoài vùng bắn nước, nhãn sắc nét nguyên vẹn"
        ),
        scene_with_sku_en=(
            "A slim gooseneck spout pours {liquid_en} at {temp_c}°C into the glass over the settled {powder_en}; "
            "the intact real SKU_REF asset stands cleanly defocused behind on the left safely dry and legible"
        ),
        scene_clean_table_vi=(
            "Trên mặt bàn trống gọn gàng, vòi ấm cổ ngỗng kim loại mờ rót dòng {liquid_vi} {temp_c}°C vào ly thủy tinh "
            "chứa lớp {powder_vi} mịn dưới đáy, khẽ cuộn thành dòng xoáy ấm tự nhiên"
        ),
        scene_clean_table_en=(
            "Over a clean, uncluttered empty tabletop, a matte gooseneck spout pours {liquid_en} at {temp_c}°C into the clear glass "
            "holding settled {powder_en}, coaxing it into a calm ascending swirl"
        ),
        continuity_start_vi="Lớp {powder_vi} nằm yên dưới đáy ly khi dòng {liquid_vi} ấm đầu tiên chạm thành ly",
        continuity_start_en="Settled {powder_en} rests at the glass base as the first warm {liquid_en} stream glides down the inner wall",
        continuity_end_vi="Ly nước đạt 75% thể tích, cuộn xoáy mây bột nhẹ theo chiều kim đồng hồ và bốc hơi ấm mỏng trên mặt thoáng",
        continuity_end_en="Glass reaches 75% fill with a gentle clockwise suspended swirl and thin warm steam lifting off the meniscus",
        framing_9x16_vi="Giữ vòi rót, dòng nước cong và ly pha chế trọn trong X=90..850, Y=300..1500",
        framing_9x16_en="Keep spout tip, curved pour arc and clear glass vessel framed within X=90..850, Y=300..1500",
        framing_16x9_vi="Vòi ấm tiến từ góc phải trên vào ly đặt tại trục 1/3 giữa, giữ nền phòng bếp ấm mờ bên trái",
        framing_16x9_en="Spout enters from upper right into center-left glass while warm out-of-focus kitchen depth fills the left third",
        avpm_matte_vi="Hơi nước mộc mỏng nhẹ tự nhiên, phản chiếu nước mềm dịu qua kính sạch, 0% loá cháy hay tia sáng",
        avpm_matte_en="Soft organic water meniscus and gentle vapor wisps under diffused backlight with zero specular flare or glare",
    ),
    "stir_dissolve": _step_spec(
        step_id="stir_dissolve",
        title_vi="Bước 4: Khuấy xoáy hòa tan chuyển đục sang trong mịn",
        title_en="Step 4: Rankine Vortex Stir & Complete Dissolution Clarity",
        powder_order=4,
        size="CU",
        lens_mm=100,
        aperture="f/2.8",
        dof_vi="Kéo nét từ thành kính trước vào tâm phễu xoáy đang tan đều bên trong ly",
        dof_en="Smooth rack focus from front glass rim into the central dissolving vortex funnel",
        duration_seconds=3.5,
        capture_fps=60,
        camera_move_vi="Đẩy dolly tiến cực chậm 4cm kết hợp kéo nét mượt vào tâm xoáy khi dung dịch trở nên đồng nhất",
        camera_move_en="Slow 4cm macro dolly-in paired with subtle focus-pull into the clearing vortex core",
        lighting_vi="Tấm tản sáng đỉnh (5000K) và đèn ngược sáng dịu phía sau (2.5:1) làm nổi độ trong trẻo chuyển dần của dung dịch",
        lighting_en="Soft overhead diffusion (5000K) and calm rear backlight (2.5:1) revealing progressive turbidity clearing",
        kelvin=5000,
        physics_vi=(
            "Đũa khuấy thủy tinh mảnh quay đều ~1.5 vòng/giây tạo phễu xoáy Rankine lõm nhẹ 6–10mm giữa mặt thoáng không va thành ly; "
            "các dải {powder_vi} ban đầu giãn dài theo đường xoắn ốc rồi phân rã hòa tan hoàn toàn, độ đục giảm đều từ mây mờ sang "
            "dung dịch {liquid_vi} đồng nhất trong mịn, vài bọt khí nhỏ tụ vào trục tâm rồi nổi êm lên mặt thoáng khi rút đũa"
        ),
        physics_en=(
            "A slender borosilicate stirring rod orbits steadily (~1.5 rev/s), carving a clean 6–10mm concave Rankine vortex funnel "
            "without hitting the glass wall; suspended {powder_en} ribbons stretch along helical streamlines and dissolve smoothly, "
            "transitioning turbidity into an even, crystal-smooth {liquid_en} solution as micro-bubbles spiral upward when the rod lifts"
        ),
        scene_with_sku_vi=(
            "Đũa thủy tinh mảnh khuấy nhẹ trong ly {liquid_vi} trên bàn đá lì; ngay bên cạnh là sản phẩm thật theo ảnh SKU_REF "
            "đứng ngay ngắn vuông góc ống kính, nhãn và màu gốc hiển thị trọn vẹn không bị che khuất"
        ),
        scene_with_sku_en=(
            "A slender glass stirring rod swirls smoothly inside the glass of {liquid_en} on matte stone; upright beside the glass stands "
            "the real SKU_REF asset square to camera with crisp, unobstructed brand typography"
        ),
        scene_clean_table_vi=(
            "Trên mặt bàn trống gọn gàng chất liệu đá mờ, đũa khuấy thủy tinh trong suốt xoay đều trong ly {liquid_vi} "
            "đang dần chuyển sang sắc trong đồng nhất ấm áp"
        ),
        scene_clean_table_en=(
            "Over a clean, uncluttered empty matte stone tabletop, a plain glass stirring rod rotates smoothly inside the clear glass "
            "as the {liquid_en} settles into uniform clarity"
        ),
        continuity_start_vi="Dung dịch đang xoay 75% ly với các dải mây {powder_vi} mảnh bắt đầu tan",
        continuity_start_en="75%-full liquid spinning gently with fine suspended {powder_en} ribbons ready to dissolve",
        continuity_end_vi="Đũa thủy tinh rút êm khỏi mặt thoáng phẳng mịn, ly nước hòa tan hoàn toàn đứng vững sáng sạch",
        continuity_end_en="Stirring rod lifts cleanly out of the calm dissolved {liquid_en}, leaving a steady, luminous finished glass",
        framing_9x16_vi="Cân ly thủy tinh và vùng khuấy xoáy nằm gọn vùng X=80..860, Y=380..1480, tránh chạm mép trên dưới và cột phải dưới",
        framing_9x16_en="Center glass vessel and stirring zone inside X=80..860, Y=380..1480 clear of top, bottom and lower-right UI zones",
        framing_16x9_vi="Ly nước và đũa khuấy đặt cân đối ở 1/3 phải/trái, chừa vùng nền tĩnh thoáng bên kia cho tiêu đề",
        framing_16x9_en="Balance the glass vessel and stirring rod on one horizontal third while preserving calm negative space across the other",
        avpm_matte_vi="Chất nước hòa tan mịn màng trong trẻo thật mắt, 0% ánh lấp lánh phô trương hay quầng sáng giả",
        avpm_matte_en="Smooth, authentic homogeneous liquid clarity with zero synthetic shimmer, glitter or glowing halos",
    ),
    "serum_drop": _step_spec(
        step_id="serum_drop",
        title_vi="Biến thể 5 / Giọt tinh chất đặc tả 1000fps",
        title_en="Variant / Step: 1000fps Viscous Essence & Serum Droplet",
        powder_order=None,
        size="ECU",
        lens_mm=100,
        aperture="f/2.8",
        dof_vi="Mặt phẳng nét Macro 1:1 siêu mỏng 2–4mm khóa sắc cạnh vào cổ giọt tinh chất đang thắt lại",
        dof_en="1:1 extreme macro 2–4mm focus slice locked razor-sharp onto the thinning viscous droplet neck",
        duration_seconds=1.5,
        capture_fps=1000,
        camera_move_vi="Máy khóa cứng trên giá macro tốc độ cao (0% rung) để bắt trọn từng mili-giây đứt cổ giọt ở 1000fps",
        camera_move_en="Rigid high-speed macro lock-off (zero camera motion) capturing millisecond viscous pinch-off at 1000fps",
        lighting_vi="Dải tản sáng phía sau chếch bên (5200K) đi xuyên qua giọt chất lỏng tạo độ khối khúc xạ trong mượt không lóa gắt",
        lighting_en="Diffused rear-side strip light (5200K) passing cleanly through the viscous drop to define translucent refractive volume without glare",
        kelvin=5200,
        physics_vi=(
            "Giọt tinh chất {liquid_vi} độ nhớt cao tích tụ tại đầu ống thủy tinh mảnh: lực hấp dẫn thắng sức căng bề mặt kéo dãn "
            "cổ chất lỏng mảnh dần (viscous filament necking) rồi tách đứt gọn; giọt rơi tự do dao động đàn hồi về hình cầu chuẩn; "
            "lúc chạm mặt chất lỏng phẳng bên dưới tạo vương miện sóng nhỏ cân đối, bật cột Worthington mảnh kèm 1–2 giọt vệ tinh "
            "và gợn sóng tròn đồng tâm khúc xạ vân sáng caustic êm dịu"
        ),
        physics_en=(
            "A viscous pendant drop of {liquid_en} swells at a slender glass pipette tip until gravity overcomes capillary tension: "
            "the viscous liquid filament necks symmetrically and pinches off cleanly; the falling drop oscillates gently into spherical "
            "equilibrium before striking the still fluid surface below, raising a symmetric micro-crown, slender Worthington rebound jet, "
            "1–2 tiny satellite droplets, and calm concentric caustic ripples"
        ),
        scene_with_sku_vi=(
            "Đầu ống nhỏ giọt thủy tinh trong phía trên chén thủy tinh nông chứa nền nước tĩnh; phía sau hơi lệch phải/trái là "
            "bao bì thật theo ảnh SKU_REF đứng rõ nét chuẩn tỷ lệ và chữ nhãn không bị mờ méo"
        ),
        scene_with_sku_en=(
            "A clear glass pipette tip hovers above a shallow transparent dish of still liquid while the intact real SKU_REF packaging "
            "stands calmly in soft rear-flank focus with faithful shape and readable label typography"
        ),
        scene_clean_table_vi=(
            "Trên mặt bàn trống gọn gàng, chỉ có đầu ống thủy tinh mảnh trong suốt treo phía trên đĩa thủy tinh nông phẳng lặng "
            "nền tối dịu, tách giọt {liquid_vi} rơi thẳng xuống mặt nước tĩnh"
        ),
        scene_clean_table_en=(
            "Over a clean, uncluttered empty tabletop, only a plain slender glass pipette tip hangs above a calm shallow glass dish "
            "against a quiet matte backdrop, releasing a single {liquid_en} droplet onto the mirror-still surface"
        ),
        continuity_start_vi="Đầu ống thủy tinh giữ giọt {liquid_vi} phình tròn căng đầy ngay phía trên mặt nước tĩnh 5cm",
        continuity_start_en="Glass pipette tip holds a swelling pendant drop of {liquid_en} suspended 5cm above the mirror-flat liquid",
        continuity_end_vi="Giọt tinh chất tan nhập mặt thoáng, để lại vòng sóng đồng tâm lan êm ra mép ly",
        continuity_end_en="Droplet merges smoothly into the fluid surface as calm concentric ripples expand outward",
        framing_9x16_vi="Đầu nhỏ giọt, quỹ đạo giọt rơi dọc và điểm chạm vương miện nằm gọn trục X=320..760, Y=350..1450",
        framing_9x16_en="Keep pipette tip, vertical fall trajectory and impact crown centered inside X=320..760, Y=350..1450",
        framing_16x9_vi="Khung ngang đặt trục giọt rơi tại giao điểm 1/3 khung, giữ hậu cảnh tối mượt đồng nhất sang hai biên",
        framing_16x9_en="Position the droplet fall axis on a rule-of-thirds line with calm uniform background falloff across both horizontal flanks",
        avpm_matte_vi="Chất tinh chất trong mượt tự nhiên, vân khúc xạ êm mắt, 0% tia lóe sao hay hạt lấp lánh giả",
        avpm_matte_en="Clean, luminous matte-diffused refraction through the droplet with zero starbursts, lens flares or glittering dots",
    ),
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
    """Strip forbidden lexical hits cleanly without leaving broken punctuation."""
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
            "reason": "Không truyền --sku-ref: tự động khóa 'mặt bàn trống gọn gàng' (chỉ quay nguyên liệu thuần khiết).",
        }
    raw = str(value).strip()
    if re.match(r"^[a-zA-Z]+://", raw):
        return {
            "status": "rejected_clean_table_fallback",
            "packaging_allowed": False,
            "clean_table_locked": True,
            "clean_table_lock_phrase": CLEAN_TABLE_LOCK_PHRASE_VI,
            "path": raw,
            "reason": "SKU_REF phải là tệp ảnh cục bộ SP_*_CUTOUT.png, không chấp nhận URL.",
        }
    path = Path(raw)
    path = (base_dir / path).resolve() if not path.is_absolute() else path.resolve()

    if not SP_CUTOUT_NAME_RE.fullmatch(path.name):
        return {
            "status": "rejected_clean_table_fallback",
            "packaging_allowed": False,
            "clean_table_locked": True,
            "clean_table_lock_phrase": CLEAN_TABLE_LOCK_PHRASE_VI,
            "path": str(path),
            "reason": f"Tên tệp '{path.name}' không đạt chuẩn SP_*_CUTOUT.png; đã khóa 'mặt bàn trống gọn gàng'.",
        }
    if not path.is_file():
        return {
            "status": "rejected_clean_table_fallback",
            "packaging_allowed": False,
            "clean_table_locked": True,
            "clean_table_lock_phrase": CLEAN_TABLE_LOCK_PHRASE_VI,
            "path": str(path),
            "reason": f"Không tìm thấy tệp SKU_REF cục bộ '{path.name}'; đã khóa 'mặt bàn trống gọn gàng'.",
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
            "reason": f"Chữ ký PNG của '{path.name}' không hợp lệ; đã khóa 'mặt bàn trống gọn gàng'.",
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
                f"Tệp '{path.name}' thiếu kênh Alpha trong suốt (color_type={color_type}); "
                "cần ảnh tách nền SP_*_CUTOUT.png, đã khóa 'mặt bàn trống gọn gàng'."
            ),
        }
    return {
        "status": "accepted",
        "packaging_allowed": True,
        "clean_table_locked": False,
        "clean_table_lock_phrase": None,
        "path": str(path),
        "dimensions": {"width": width, "height": height, "color_type": color_type, "has_alpha": True},
        "reason": f"Khóa cứng SKU_REF hợp lệ ({path.name}, {width}×{height}px, Alpha OK).",
    }


def validate_overlay_rect_9x16(x: int | float, y: int | float, width: int | float, height: int | float) -> dict:
    """Verify an overlay bounding box (x, y, width, height) against all 5 forbidden 9:16 black zones."""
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


def parse_overlay_rect_arg(raw: str) -> tuple[float, float, float, float]:
    parts = [p.strip() for p in str(raw).split(",")]
    if len(parts) != 4:
        raise ValueError(f"--overlay-rect phải có dạng X,Y,W,H (ví dụ 80,320,760,180), nhận được '{raw}'")
    try:
        vals = tuple(float(p) for p in parts)
    except ValueError as exc:
        raise ValueError(f"--overlay-rect chứa giá trị không phải số: '{raw}'") from exc
    if vals[2] <= 0 or vals[3] <= 0:
        raise ValueError(f"--overlay-rect cần W > 0 và H > 0: '{raw}'")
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
    """Build validated 9:16 (root) and Ngang\\16:9 output path descriptors."""
    brand_clean = " ".join(brand.split())
    title_clean = " ".join(title_vi.split())
    if not brand_clean or not title_clean:
        raise ValueError("Cần đầy đủ 'brand' và 'title_vi' để lập tên tệp bàn giao chuẩn.")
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


def calc_optimal_generate_seconds(duration_seconds: float, engine: str) -> int:
    """Compute credit-optimal clip generation length per video engine."""
    if engine == "flow":
        return int(min(8, max(3, math.ceil(duration_seconds))))
    if engine == "gemini-pro":
        return 5 if duration_seconds <= 5.0 else 8
    if engine == "sora":
        return 5 if duration_seconds <= 5.0 else 10
    raise ValueError(f"Engine không hợp lệ: {engine}")


def wave_pacing_ok(durations: list[float], limit: int = 3) -> bool:
    """Ensure no more than `limit` consecutive shots share the same duration."""
    if not durations:
        return True
    run = 1
    for a, b in zip(durations, durations[1:]):
        run = run + 1 if a == b else 1
        if run > limit:
            return False
    return True


def capture_speed_line(capture_fps: int, deliver_fps: int) -> tuple[str, str]:
    if capture_fps > deliver_fps:
        factor = round(capture_fps / deliver_fps, 2)
        return (
            f"Quay tốc độ cao {capture_fps} khung/giây, phát {deliver_fps} khung/giây (chậm {factor:g}×)",
            f"High-speed capture at {capture_fps} fps, delivered at {deliver_fps} fps ({factor:g}× slow motion)",
        )
    if capture_fps < deliver_fps:
        factor = round(deliver_fps / capture_fps, 2)
        return (
            f"Quay tua nhanh {capture_fps} khung/giây, phát {deliver_fps} khung/giây (nhanh {factor:g}×)",
            f"Time-lapse capture at {capture_fps} fps, delivered at {deliver_fps} fps ({factor:g}× faster)",
        )
    return (
        f"Quay tốc độ thực {deliver_fps} khung/giây",
        f"Real-time capture at {deliver_fps} fps",
    )


def steam_physics_descriptor(temp_c: int) -> tuple[str, str]:
    """Derive physically accurate water-vapor plume behavior from water temperature."""
    if not (35 <= temp_c <= 85):
        raise ValueError("--water-temp-c phải nằm trong khoảng thực tế 35–85°C")
    if temp_c < 45:
        return (
            "làn ẩm ấm siêu mảnh gần như vô hình không khói dày trên mặt nước",
            "nearly invisible ultra-thin warmth shimmer without dense steam wisps",
        )
    if temp_c <= 65:
        return (
            "những sợi hơi ấm mỏng nhẹ chuyển từ chảy tầng sang uốn lượn chậm trên mặt nước",
            "delicate thin warm steam wisps transitioning from laminar lift into gentle slow curls",
        )
    return (
        "làn hơi nước ấm rõ nét cuộn xoắn nhiệt dâng đều lên khỏi mặt thoáng không sôi sục",
        "defined warm vapor curls rising steadily by thermal convection off the meniscus without boiling agitation",
    )


def build_negative_prompt(packaging_allowed: bool, zero_bling: bool) -> dict[str, str]:
    vi_parts = [
        "không biến dạng giải phẫu ngón tay",
        "không méo thành ly thủy tinh",
        "không nhấp nháy khung hình",
        "không chữ tự sinh",
        "không vật lý chất lỏng giả hoặc vỡ giật cục",
    ]
    en_parts = [
        "no deformed fingers or hands",
        "no warped glass rim geometry",
        "no frame flicker",
        "no generated text",
        "no jittery or synthetic fluid glitches",
    ]
    if not packaging_allowed:
        vi_parts.insert(0, "không hộp, chai, lọ, hũ, tuýp, gói stick, bao bì, tem nhãn hay logo tự sinh")
        en_parts.insert(0, "no boxes, bottles, jars, tubes, sachets, stick packs, labels or logos on tabletop")
    else:
        vi_parts.insert(0, "không đổi hình dáng, tỷ lệ, màu sắc hay tự thêm chữ ngoài tệp SP_*_CUTOUT.png đính kèm")
        en_parts.insert(0, "no altered packaging shape, colour, tear seam or invented print beyond attached SP_*_CUTOUT.png")
    if zero_bling:
        vi_parts.append("0% Bling, không hạt lấp lánh, không kim tuyến, không bụi vàng, không ngôi sao, không lens flare")
        en_parts.append("0% Bling, no glitter, no sparkles, no shimmer, no gold dust, no starbursts, no lens flares")
    return {"vi": ", ".join(vi_parts), "en": ", ".join(en_parts)}


def _sanitize_material_text(text: str, *, packaging_allowed: bool, zero_bling: bool) -> tuple[str, list[str], list[str]]:
    cleaned = " ".join(str(text or "").split())
    pkg_hits: list[str] = []
    bling_scrubbed: list[str] = []
    if not packaging_allowed and cleaned:
        hits = packaging_hits(cleaned)
        cleaned, sub_hits = scrub_pattern_terms(cleaned, PACKAGING_RE)
        pkg_hits = sorted(set(hits + sub_hits))
    if zero_bling and cleaned:
        cleaned, bling_scrubbed = scrub_pattern_terms(cleaned, BLING_RE)
    return cleaned, pkg_hits, bling_scrubbed


def render_step_prompt(
    *,
    shot_id: str,
    spec: dict,
    aspect: str,
    engine: str,
    brand: str,
    deliver_fps: int,
    water_temp_c: int,
    powder_vi: str,
    powder_en: str,
    liquid_vi: str,
    liquid_en: str,
    sku_gate: dict,
    zero_bling: bool,
    step_position_label: str,
) -> dict[str, str]:
    """Assemble deterministic bilingual Vietnamese–English prompt for one step, engine, and aspect."""
    frame_meta = FRAMES[aspect]
    engine_meta = ENGINE_CONTRACTS[engine]
    steam_vi, steam_en = steam_physics_descriptor(water_temp_c)

    fmt_vars = {
        "powder_vi": powder_vi,
        "powder_en": powder_en,
        "liquid_vi": liquid_vi,
        "liquid_en": liquid_en,
        "temp_c": water_temp_c,
        "steam_vi": steam_vi,
        "steam_en": steam_en,
    }

    physics_vi = spec["physics_vi"].format(**fmt_vars)
    physics_en = spec["physics_en"].format(**fmt_vars)
    scene_vi = (spec["scene_with_sku_vi"] if sku_gate["packaging_allowed"] else spec["scene_clean_table_vi"]).format(**fmt_vars)
    scene_en = (spec["scene_with_sku_en"] if sku_gate["packaging_allowed"] else spec["scene_clean_table_en"]).format(**fmt_vars)
    cont_start_vi = spec["continuity_start_vi"].format(**fmt_vars)
    cont_start_en = spec["continuity_start_en"].format(**fmt_vars)
    cont_end_vi = spec["continuity_end_vi"].format(**fmt_vars)
    cont_end_en = spec["continuity_end_en"].format(**fmt_vars)
    framing_vi = spec["framing_9x16_vi"] if aspect == "9:16" else spec["framing_16x9_vi"]
    framing_en = spec["framing_9x16_en"] if aspect == "9:16" else spec["framing_16x9_en"]
    speed_vi, speed_en = capture_speed_line(spec["capture_fps"], deliver_fps)
    gen_sec = calc_optimal_generate_seconds(spec["duration_seconds"], engine)

    step_tag = spec["step_type"]
    if not sku_gate["packaging_allowed"] and step_tag == "tear_stick":
        step_tag = "prep-open"

    vi_lines = [
        f"[{shot_id} · {step_tag} ({step_position_label}) · {aspect} · {engine_meta['display_name']} · {brand}]",
        f"ỐNG KÍNH VẬT LÝ: {spec['shot_size']} · {spec['lens_mm']}mm {spec['aperture']} ({spec['dof_vi']}).",
        f"CHUYỂN ĐỘNG MÁY: {spec['camera_move_vi']}.",
        f"BỐI CẢNH & THAO TÁC: {scene_vi}.",
        f"MÔ PHỎNG VẬT LÝ CHUYÊN SÂU: {physics_vi}.",
        f"ÁNH SÁNG VẬT LÝ: {spec['lighting_vi']} ({spec['kelvin']}K).",
        f"TỐC ĐỘ HÌNH: {speed_vi}; thời lượng dựng {spec['duration_seconds']:g}s (tạo clip {gen_sec}s).",
        f"LIÊN KẾT CẢNH (CONTINUITY): Đầu cú: {cont_start_vi} → Cuối cú: {cont_end_vi}.",
        f"BỐ CỤC {aspect}: {framing_vi}. {frame_meta['safe_zone_note_vi']}",
        (
            f"KHÓA SKU THẬT: {SKU_ATTACHED_LOCK_VI}"
            if sku_gate["packaging_allowed"]
            else f"KHÓA BỀ MẶT SẠCH: {CLEAN_TABLE_LOCK_VI}"
        ),
    ]
    en_lines = [
        f"[{shot_id} · {step_tag} ({step_position_label}) · {aspect} · {engine_meta['display_name']} · {brand}]",
        f"OPTICS: {spec['shot_size']} · {spec['lens_mm']}mm {spec['aperture']} ({spec['dof_en']}).",
        f"CAMERA MOVEMENT: {spec['camera_move_en']}.",
        f"SCENE & ACTION: {scene_en}.",
        f"FLUID & PARTICLE PHYSICS: {physics_en}.",
        f"MOTIVATED LIGHTING: {spec['lighting_en']} ({spec['kelvin']}K).",
        f"FRAME RATE & TIMING: {speed_en}; edit duration {spec['duration_seconds']:g}s (generate {gen_sec}s).",
        f"CONTINUITY BRIDGE: Start state: {cont_start_en} -> End state: {cont_end_en}.",
        f"FRAMING {aspect}: {framing_en}. {frame_meta['safe_zone_note_en']}",
        (
            f"SKU LOCK: {SKU_ATTACHED_LOCK_EN}"
            if sku_gate["packaging_allowed"]
            else f"CLEAN TABLETOP LOCK: {CLEAN_TABLE_LOCK_EN}"
        ),
    ]

    if zero_bling:
        vi_lines.append(f"CHUẨN AVPM (0% HIỆU ỨNG PHÔ TRƯƠNG): {spec['avpm_matte_vi']}")
        en_lines.append(f"AVPM MATTE EDITORIAL STANDARD (0% flashy effects): {spec['avpm_matte_en']}")

    vi_lines.append(f"NGUYÊN TẮC ENGINE: {engine_meta['rule_vi']}")
    en_lines.append(f"ENGINE CONTRACT: {engine_meta['rule_en']}")

    vi_text = "\n".join(vi_lines)
    en_text = "\n".join(en_lines)

    if zero_bling:
        vi_text, _ = scrub_pattern_terms(vi_text, BLING_RE)
        en_text, _ = scrub_pattern_terms(en_text, BLING_RE)
        b_vi, b_en = bling_hits(vi_text), bling_hits(en_text)
        if b_vi or b_en:
            raise RuntimeError(f"{shot_id} ({aspect}/{engine}): vi phạm 0% Bling cho AVPM (vi={b_vi}, en={b_en})")

    if not sku_gate["packaging_allowed"]:
        p_vi, p_en = packaging_hits(vi_text), packaging_hits(en_text)
        if p_vi or p_en:
            raise RuntimeError(f"{shot_id} ({aspect}/{engine}): rò rỉ từ vựng bao bì khi khóa bàn trống (vi={p_vi}, en={p_en})")

    return {"vi": vi_text, "en": en_text}


def compile_preparation_prompts(
    *,
    step_type: str | None = None,
    chain_4step: bool = False,
    ritual: str = "powder_4step",
    sku_ref: str | None = None,
    brand: str = "HTPM",
    engine: str = "all",
    aspect: str = "both",
    deliver_fps: int = 24,
    water_temp_c: int = 55,
    powder_color_vi: str = "bột thảo mộc vàng kem siêu mịn",
    powder_color_en: str = "ultra-fine cream-ivory herbal powder",
    liquid_color_vi: str = "nước tinh chất thảo mộc hổ phách trong dịu",
    liquid_color_en: str = "clear warm amber botanical infusion",
    title_vi: str | None = None,
    date_yymmdd: str = "261129",
    overlay_rects_9x16: list[tuple[float, float, float, float]] | None = None,
    base_dir: Path | None = None,
    strict_sku: bool = False,
    strict_safe_zone: bool = False,
) -> dict:
    """Compile bilingual fluid/powder/droplet physics prompts for a single step or 4-step preparation chain."""
    if step_type is not None and step_type not in STEP_TYPES:
        raise ValueError(f"--step-type phải là một trong: {', '.join(STEP_TYPES)}")
    if ritual not in RITUALS:
        raise ValueError(f"--ritual phải là một trong: {', '.join(RITUALS)}")
    if engine not in ENGINE_CLI_CHOICES:
        raise ValueError(f"--engine phải là một trong: {', '.join(ENGINE_CLI_CHOICES)}")
    if aspect not in ASPECT_CHOICES:
        raise ValueError(f"--aspect phải là một trong: {', '.join(ASPECT_CHOICES)}")
    if deliver_fps not in (24, 25, 30):
        raise ValueError("--fps phải là 24, 25 hoặc 30")

    steam_physics_descriptor(water_temp_c)

    brand_clean = " ".join(str(brand or "HTPM").split())
    if not brand_clean:
        raise ValueError("--brand không được để trống")
    zero_bling = is_avpm_brand(brand_clean)

    base = (base_dir or Path.cwd()).resolve()
    sku_gate = validate_sp_cutout_sku(sku_ref, base)
    if strict_sku and not sku_gate["packaging_allowed"]:
        raise ValueError(
            sku_gate["reason"] if sku_ref is not None else "Thiếu --sku-ref SP_*_CUTOUT.png hợp lệ khi bật --strict-sku."
        )

    p_vi, p_pkg_1, p_bl_1 = _sanitize_material_text(powder_color_vi, packaging_allowed=sku_gate["packaging_allowed"], zero_bling=zero_bling)
    p_en, p_pkg_2, p_bl_2 = _sanitize_material_text(powder_color_en, packaging_allowed=sku_gate["packaging_allowed"], zero_bling=zero_bling)
    l_vi, l_pkg_1, l_bl_1 = _sanitize_material_text(liquid_color_vi, packaging_allowed=sku_gate["packaging_allowed"], zero_bling=zero_bling)
    l_en, l_pkg_2, l_bl_2 = _sanitize_material_text(liquid_color_en, packaging_allowed=sku_gate["packaging_allowed"], zero_bling=zero_bling)

    all_sanitized_pkg = sorted(set(p_pkg_1 + p_pkg_2 + l_pkg_1 + l_pkg_2))
    all_scrubbed_bling = sorted(set(p_bl_1 + p_bl_2 + l_bl_1 + l_bl_2))
    if strict_sku and all_sanitized_pkg:
        raise ValueError(f"Phát hiện từ vựng bao bì {all_sanitized_pkg} trong mô tả nguyên liệu khi không có SP_*_CUTOUT.png")

    p_vi = p_vi or "bột mịn màu kem tự nhiên"
    p_en = p_en or "fine cream-coloured milled powder"
    l_vi = l_vi or "nước ấm trong dịu"
    l_en = l_en or "clear warm botanical water"
    sku_gate = dict(sku_gate, sanitized_packaging_hits=all_sanitized_pkg)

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

    effective_ritual = ritual
    if step_type == "serum_drop" and chain_4step:
        effective_ritual = "elixir_serum_4step"

    if step_type is None or chain_4step:
        selected_steps = list(RITUALS[effective_ritual])
        mode_name = f"4step_chain:{effective_ritual}"
    else:
        selected_steps = [step_type]
        mode_name = f"single_step:{step_type}"

    default_title = (
        f"chuỗi 4 bước pha chế {effective_ritual.replace('_', ' ')}"
        if len(selected_steps) == 4
        else f"vật lý pha chế {selected_steps[0].replace('_', ' ')}"
    )
    effective_title_vi = " ".join((title_vi or default_title).split())
    delivery_plan = build_delivery_filenames(brand_clean, effective_title_vi, date_yymmdd, aspect=aspect)

    selected_engines = ENGINES if engine == "all" else (engine,)
    selected_aspects = ("9:16", "16:9") if aspect == "both" else (aspect,)
    refs = {"SKU_REF": sku_gate["path"]} if sku_gate["packaging_allowed"] else {}
    negative_prompt = build_negative_prompt(sku_gate["packaging_allowed"], zero_bling)

    deliveries: dict[str, dict] = {}
    for ratio in selected_aspects:
        delivery_key = FRAMES[ratio]["delivery_key"]
        compiled_steps: list[dict] = []
        for idx, st in enumerate(selected_steps, start=1):
            spec = STEP_SPECS[st]
            shot_id = f"P{idx:02d}"
            pos_label = (
                f"bước {idx}/4 chuỗi {effective_ritual}"
                if len(selected_steps) == 4
                else (f"bước {spec['powder_4step_order']}/4" if spec["powder_4step_order"] else "biến thể giọt tinh chất")
            )
            prompts_by_engine: dict[str, dict] = {}
            for eng in selected_engines:
                gen_sec = calc_optimal_generate_seconds(spec["duration_seconds"], eng)
                bi = render_step_prompt(
                    shot_id=shot_id,
                    spec=spec,
                    aspect=ratio,
                    engine=eng,
                    brand=brand_clean,
                    deliver_fps=deliver_fps,
                    water_temp_c=water_temp_c,
                    powder_vi=p_vi,
                    powder_en=p_en,
                    liquid_vi=l_vi,
                    liquid_en=l_en,
                    sku_gate=sku_gate,
                    zero_bling=zero_bling,
                    step_position_label=pos_label,
                )
                prompts_by_engine[eng] = {
                    "engine": eng,
                    "video_mode": ENGINE_CONTRACTS[eng]["video_mode"],
                    "generate_seconds": gen_sec,
                    "vi": bi["vi"],
                    "en": bi["en"],
                }

            step_entry = {
                "shot_id": shot_id,
                "step_type": st,
                "title_vi": spec["title_vi"],
                "title_en": spec["title_en"],
                "shot_size": spec["shot_size"],
                "lens_mm": spec["lens_mm"],
                "aperture": spec["aperture"],
                "capture_fps": spec["capture_fps"],
                "playback_fps": deliver_fps,
                "speed_factor": round(spec["capture_fps"] / deliver_fps, 3),
                "duration_seconds": spec["duration_seconds"],
                "requires_sku_attachment": sku_gate["packaging_allowed"],
                "refs": copy.deepcopy(refs),
                "prompts_by_engine": prompts_by_engine,
                "negative_prompt": negative_prompt,
            }
            if ratio == "9:16":
                step_entry["overlay_safe_zone"] = VERTICAL_9X16_SAFE_ZONE["universal_safe_rect"]
            compiled_steps.append(step_entry)

        entry = {
            **delivery_plan[delivery_key],
            "steps": compiled_steps,
        }
        if ratio == "9:16":
            entry["overlay_safe_zone"] = VERTICAL_9X16_SAFE_ZONE
            if overlay_checks:
                entry["overlay_region_checks"] = overlay_checks
        deliveries[delivery_key] = entry

    durations = [STEP_SPECS[st]["duration_seconds"] for st in selected_steps]
    return {
        "version": VERSION,
        "mode": mode_name,
        "selected_steps": selected_steps,
        "ritual": effective_ritual,
        "brand": brand_clean,
        "zero_bling_enforced": zero_bling,
        "delivery_fps": deliver_fps,
        "water_temp_c": water_temp_c,
        "materials": {
            "powder": {"vi": p_vi, "en": p_en},
            "liquid": {"vi": l_vi, "en": l_en},
        },
        "requires_sku_attachment": sku_gate["packaging_allowed"],
        "refs": refs,
        "sku_gate": sku_gate,
        "negative_prompt": negative_prompt,
        "deliveries": deliveries,
        "audits": {
            "step_count": len(selected_steps),
            "is_4step_sequence": len(selected_steps) == 4,
            "total_edit_duration_seconds": round(sum(durations), 2),
            "wave_pacing_ok": wave_pacing_ok(durations),
            "avpm_zero_bling_active": zero_bling,
            "avpm_scrubbed_bling_terms": all_scrubbed_bling,
            "clean_table_locked": sku_gate["clean_table_locked"],
            "flow_ingredients_count": len(refs),
            "flow_ingredients_limit_ok": len(refs) <= ENGINE_CONTRACTS["flow"]["max_reference_ingredients"],
            "safe_zone_9x16_violations": safe_zone_violations,
        },
    }


def list_step_specs() -> list[dict]:
    """Return compact metadata summary for all 5 physical preparation steps."""
    return [
        {
            "step_type": spec["step_type"],
            "title_vi": spec["title_vi"],
            "title_en": spec["title_en"],
            "powder_4step_order": spec["powder_4step_order"],
            "shot_size": spec["shot_size"],
            "lens_mm": spec["lens_mm"],
            "aperture": spec["aperture"],
            "capture_fps": spec["capture_fps"],
            "duration_seconds": spec["duration_seconds"],
            "kelvin": spec["kelvin"],
        }
        for spec in STEP_SPECS.values()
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
            "V25 Product Pour, Splash & Powder Physics Prompter — biên dịch mô phỏng vật lý hạt bột mịn, "
            "dòng nước ấm xoáy và giọt tinh chất song ngữ Việt–Anh cho chuỗi 4 bước pha chế khóa SKU_REF."
        )
    )
    parser.add_argument(
        "--step-type",
        choices=STEP_TYPES,
        default=None,
        help="Bước pha chế đơn lẻ (tear_stick | pour_powder | pour_warm_water | stir_dissolve | serum_drop); bỏ trống để xuất chuỗi 4 bước.",
    )
    parser.add_argument("--chain-4step", action="store_true", help="Biên dịch đầy đủ chuỗi 4 bước pha chế liên hoàn.")
    parser.add_argument("--ritual", choices=tuple(RITUALS), default="powder_4step", help="Mẫu chuỗi 4 bước (powder_4step | elixir_serum_4step).")
    parser.add_argument("--sku-ref", default=None, help="Ảnh sản phẩm tách nền thật SP_*_CUTOUT.png (chữ ký PNG + Alpha).")
    parser.add_argument("--brand", default="HTPM", help="Thương hiệu (AVPM / An Vượng Pharma tự động cưỡng chế 0% Bling).")
    parser.add_argument("--engine", choices=ENGINE_CLI_CHOICES, default="all", help="Engine đích (all | flow | gemini-pro | sora).")
    parser.add_argument("--aspect", choices=ASPECT_CHOICES, default="both", help="Tỷ lệ xuất (both | 9:16 | 16:9).")
    parser.add_argument("--fps", type=int, choices=(24, 25, 30), default=24, help="FPS phát bàn giao (mặc định 24fps TVC).")
    parser.add_argument("--water-temp-c", type=int, default=55, help="Nhiệt độ nước ấm °C (35–85, mặc định 55°C).")
    parser.add_argument("--powder-color-vi", default="bột thảo mộc vàng kem siêu mịn", help="Mô tả chất bột tiếng Việt.")
    parser.add_argument("--powder-color-en", default="ultra-fine cream-ivory herbal powder", help="Mô tả chất bột tiếng Anh.")
    parser.add_argument("--liquid-color-vi", default="nước tinh chất thảo mộc hổ phách trong dịu", help="Mô tả chất lỏng tiếng Việt.")
    parser.add_argument("--liquid-color-en", default="clear warm amber botanical infusion", help="Mô tả chất lỏng tiếng Anh.")
    parser.add_argument("--title-vi", default=None, help="Tiêu đề tiếng Việt có dấu cho tên tệp bàn giao YYMMDD.")
    parser.add_argument("--date-yymmdd", default="261129", help="Ngày YYMMDD cho tên tệp final.mp4.")
    parser.add_argument("--overlay-rect", action="append", default=[], help="Kiểm tra vùng phủ 9:16 X,Y,W,H theo 5 Vùng Đen Cấm.")
    parser.add_argument("--strict-sku", action="store_true", help="Trả mã lỗi 2 nếu thiếu/hỏng SP_*_CUTOUT.png hoặc rò rỉ từ bao bì.")
    parser.add_argument("--strict-safe-zone", action="store_true", help="Trả mã lỗi 2 nếu overlay chạm 5 Vùng Đen Cấm 9:16.")
    parser.add_argument("--list-steps", action="store_true", help="Liệt kê 5 bước vật lý dạng JSON.")
    parser.add_argument("--out-prompts-json", type=Path, default=None, help="Đường dẫn tệp manifest prompt JSON UTF-8.")
    parser.add_argument("--self-test", action="store_true", help="Chạy bộ 18 ca kiểm thử V25 tích hợp.")
    args = parser.parse_args(argv)

    if args.self_test:
        if args.out_prompts_json is not None:
            parser.error("--self-test chạy độc lập, không truyền kèm --out-prompts-json")
        return run_self_tests()

    if args.list_steps:
        print(json.dumps({"version": VERSION, "total": len(STEP_SPECS), "steps": list_step_specs()}, ensure_ascii=False, indent=2))
        return 0

    try:
        parsed_rects = [parse_overlay_rect_arg(r) for r in args.overlay_rect]
        manifest = compile_preparation_prompts(
            step_type=args.step_type,
            chain_4step=args.chain_4step,
            ritual=args.ritual,
            sku_ref=args.sku_ref,
            brand=args.brand,
            engine=args.engine,
            aspect=args.aspect,
            deliver_fps=args.fps,
            water_temp_c=args.water_temp_c,
            powder_color_vi=args.powder_color_vi,
            powder_color_en=args.powder_color_en,
            liquid_color_vi=args.liquid_color_vi,
            liquid_color_en=args.liquid_color_en,
            title_vi=args.title_vi,
            date_yymmdd=args.date_yymmdd,
            overlay_rects_9x16=parsed_rects,
            base_dir=Path.cwd(),
            strict_sku=args.strict_sku,
            strict_safe_zone=args.strict_safe_zone,
        )
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"LỖI V25 MÔ PHỎNG VẬT LÝ PHA CHẾ: {exc}", file=sys.stderr)
        return 2

    if args.out_prompts_json is not None:
        target = args.out_prompts_json.resolve()
        if not target.parent.is_dir():
            print(f"LỖI V25 MÔ PHỎNG VẬT LÝ PHA CHẾ: Thư mục cha chưa tồn tại: {target.parent}", file=sys.stderr)
            return 2
        if manifest["requires_sku_attachment"] and target == Path(manifest["refs"]["SKU_REF"]).resolve():
            print("LỖI V25 MÔ PHỎNG VẬT LÝ PHA CHẾ: --out-prompts-json không được ghi đè ảnh SKU_REF", file=sys.stderr)
            return 2
        write_atomic_json(target, manifest)
        print(
            f"OK V25 · steps={','.join(manifest['selected_steps'])} · brand={manifest['brand']} · "
            f"zero_bling={manifest['zero_bling_enforced']} · sku={manifest['sku_gate']['status']} · {target}"
        )
    else:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


def _build_minimal_png(*, width: int = 8, height: int = 8, rgba: bool = True) -> bytes:
    """Create a genuine spec-compliant PNG image (RGBA or opaque RGB) using Python stdlib only."""
    color_type = 6 if rgba else 2
    pixel = b"\xd8\x9b\x42\xff" if rgba else b"\xd8\x9b\x42"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    raw = b"".join(b"\x00" + pixel * width for _ in range(height))
    idat = zlib.compress(raw)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class V25PourSplashPowderTests(unittest.TestCase):
    def setUp(self):
        skill_dir = Path(__file__).resolve().parents[1]
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory(dir=skill_dir, prefix=".v25-selftest-")))
        self.valid_sku = self.tmp / "SP_AVPM_DIEU_KINH_CUTOUT.png"
        self.valid_sku.write_bytes(_build_minimal_png(width=12, height=12, rgba=True))
        self.opaque_sku = self.tmp / "SP_OPAQUE_CUTOUT.png"
        self.opaque_sku.write_bytes(_build_minimal_png(width=8, height=8, rgba=False))
        self.bad_name_sku = self.tmp / "dieu_kinh.png"
        self.bad_name_sku.write_bytes(_build_minimal_png(width=8, height=8, rgba=True))
        self.corrupt_sku = self.tmp / "SP_CORRUPT_CUTOUT.png"
        self.corrupt_sku.write_text("không phải tệp png", encoding="utf-8")

    def test_01_step_catalog_has_all_5_required_physics_steps(self):
        steps = list_step_specs()
        self.assertEqual([s["step_type"] for s in steps], list(STEP_TYPES))
        self.assertEqual(len(steps), 5)
        for spec in STEP_SPECS.values():
            self.assertTrue(spec["physics_vi"] and spec["physics_en"])
            self.assertGreater(spec["capture_fps"], 24)
            self.assertGreater(spec["lens_mm"], 50)

    def test_02_single_step_compile_each_of_5_steps_with_valid_sku(self):
        expected_cues = {
            "tear_stick": ("đường khía", "15°", "tĩnh điện"),
            "pour_powder": ("50–120 µm", "Rayleigh", "9.81"),
            "pour_warm_water": ("laminar", "cổ ngỗng", "1.333"),
            "stir_dissolve": ("Rankine", "hòa tan", "xoắn ốc"),
            "serum_drop": ("1000", "Worthington", "sức căng bề mặt"),
        }
        for st, (cue1, cue2, cue3) in expected_cues.items():
            with self.subTest(step_type=st):
                m = compile_preparation_prompts(
                    step_type=st,
                    sku_ref=self.valid_sku.name,
                    brand="HTPM",
                    base_dir=self.tmp,
                )
                self.assertEqual(m["selected_steps"], [st])
                self.assertTrue(m["requires_sku_attachment"])
                step = m["deliveries"]["9:16"]["steps"][0]
                self.assertEqual(step["refs"]["SKU_REF"], str(self.valid_sku.resolve()))
                prompt_vi = step["prompts_by_engine"]["flow"]["vi"]
                prompt_en = step["prompts_by_engine"]["flow"]["en"]
                combined = prompt_vi + "\n" + prompt_en
                self.assertIn(cue1, combined)
                self.assertIn(cue2, combined)
                self.assertIn(cue3, combined)
                self.assertIn("SKU_REF", prompt_en)

    def test_03_full_4step_powder_sequence_and_wave_pacing(self):
        m = compile_preparation_prompts(sku_ref=self.valid_sku.name, brand="HTPM", base_dir=self.tmp)
        self.assertEqual(m["selected_steps"], ["tear_stick", "pour_powder", "pour_warm_water", "stir_dissolve"])
        self.assertTrue(m["audits"]["is_4step_sequence"])
        self.assertTrue(m["audits"]["wave_pacing_ok"])
        self.assertAlmostEqual(m["audits"]["total_edit_duration_seconds"], 9.5, places=2)
        steps = m["deliveries"]["9:16"]["steps"]
        self.assertEqual([s["shot_id"] for s in steps], ["P01", "P02", "P03", "P04"])
        self.assertEqual([s["duration_seconds"] for s in steps], [2.0, 1.5, 2.5, 3.5])

    def test_04_elixir_serum_4step_ritual_includes_serum_drop(self):
        m = compile_preparation_prompts(
            step_type="serum_drop",
            chain_4step=True,
            sku_ref=self.valid_sku.name,
            brand="HTPM",
            base_dir=self.tmp,
        )
        self.assertEqual(m["ritual"], "elixir_serum_4step")
        self.assertEqual(m["selected_steps"], ["tear_stick", "pour_warm_water", "serum_drop", "stir_dissolve"])
        self.assertTrue(m["audits"]["wave_pacing_ok"])
        serum_step = m["deliveries"]["9:16"]["steps"][2]
        self.assertEqual(serum_step["capture_fps"], 1000)
        self.assertGreater(serum_step["speed_factor"], 40.0)

    def test_05_water_temperature_physics_adaptation(self):
        cool = compile_preparation_prompts(step_type="pour_warm_water", water_temp_c=40, base_dir=self.tmp)
        hot = compile_preparation_prompts(step_type="pour_warm_water", water_temp_c=75, base_dir=self.tmp)
        self.assertIn("40°C", cool["deliveries"]["9:16"]["steps"][0]["prompts_by_engine"]["flow"]["vi"])
        self.assertIn("gần như vô hình", cool["deliveries"]["9:16"]["steps"][0]["prompts_by_engine"]["flow"]["vi"])
        self.assertIn("75°C", hot["deliveries"]["9:16"]["steps"][0]["prompts_by_engine"]["flow"]["en"])
        self.assertIn("thermal convection", hot["deliveries"]["9:16"]["steps"][0]["prompts_by_engine"]["flow"]["en"])
        with self.assertRaisesRegex(ValueError, "35–85"):
            compile_preparation_prompts(step_type="pour_warm_water", water_temp_c=98, base_dir=self.tmp)

    def test_06_custom_powder_and_liquid_colors_scrubbed_safely(self):
        m = compile_preparation_prompts(
            step_type="pour_powder",
            brand="AVPM",
            powder_color_vi="bột cốm hồng mịn lấp lánh bụi vàng trong gói bột",
            powder_color_en="fine rose powder with gold dust inside sachet",
            base_dir=self.tmp,
        )
        self.assertGreaterEqual(len(m["sku_gate"]["sanitized_packaging_hits"]), 2)
        self.assertGreaterEqual(len(m["audits"]["avpm_scrubbed_bling_terms"]), 2)
        p_vi = m["deliveries"]["9:16"]["steps"][0]["prompts_by_engine"]["flow"]["vi"]
        p_en = m["deliveries"]["9:16"]["steps"][0]["prompts_by_engine"]["flow"]["en"]
        self.assertEqual(packaging_hits(p_vi), [])
        self.assertEqual(packaging_hits(p_en), [])
        self.assertEqual(bling_hits(p_vi), [])
        self.assertEqual(bling_hits(p_en), [])

    def test_07_valid_sp_cutout_png_locks_sku_and_flow_ingredients_cap(self):
        m = compile_preparation_prompts(
            sku_ref=self.valid_sku.name,
            brand="HTPM",
            engine="flow",
            base_dir=self.tmp,
        )
        self.assertEqual(m["sku_gate"]["status"], "accepted")
        self.assertEqual(m["sku_gate"]["dimensions"], {"width": 12, "height": 12, "color_type": 6, "has_alpha": True})
        self.assertEqual(m["audits"]["flow_ingredients_count"], 1)
        self.assertTrue(m["audits"]["flow_ingredients_limit_ok"])
        for step in m["deliveries"]["9:16"]["steps"]:
            self.assertIn("SP_*_CUTOUT.png", step["prompts_by_engine"]["flow"]["vi"])
            self.assertNotIn("mặt bàn trống gọn gàng", step["prompts_by_engine"]["flow"]["vi"])

    def test_08_missing_or_invalid_sku_falls_back_to_clean_table_zero_packaging_leak(self):
        bad_refs = [None, self.bad_name_sku.name, self.opaque_sku.name, self.corrupt_sku.name, "SP_MISSING_CUTOUT.png", "https://bad/SP_X_CUTOUT.png"]
        for ref in bad_refs:
            for st in STEP_TYPES:
                with self.subTest(sku_ref=ref, step=st):
                    m = compile_preparation_prompts(step_type=st, sku_ref=ref, brand="HTPM", base_dir=self.tmp)
                    self.assertFalse(m["requires_sku_attachment"])
                    self.assertTrue(m["sku_gate"]["clean_table_locked"])
                    self.assertEqual(m["refs"], {})
                    for ratio_key in ("9:16", "Ngang\\16:9"):
                        step = m["deliveries"][ratio_key]["steps"][0]
                        for eng in ENGINES:
                            p_vi = step["prompts_by_engine"][eng]["vi"]
                            p_en = step["prompts_by_engine"][eng]["en"]
                            self.assertIn("mặt bàn trống gọn gàng", p_vi)
                            self.assertIn("clean, uncluttered empty tabletop", p_en)
                            self.assertEqual(packaging_hits(p_vi), [])
                            self.assertEqual(packaging_hits(p_en), [])

    def test_09_strict_sku_rejects_missing_or_invalid_sku_and_leaked_packaging(self):
        with self.assertRaises(ValueError):
            compile_preparation_prompts(step_type="tear_stick", sku_ref=None, strict_sku=True, base_dir=self.tmp)
        with self.assertRaises(ValueError):
            compile_preparation_prompts(step_type="tear_stick", sku_ref=self.opaque_sku.name, strict_sku=True, base_dir=self.tmp)

    def test_10_vietnamese_homophones_preserved_without_false_positive(self):
        m = compile_preparation_prompts(
            step_type="stir_dissolve",
            powder_color_vi="bột mịn màu kem dịu nhẹ giữ bình tĩnh trong phòng họp",
            base_dir=self.tmp,
        )
        self.assertEqual(m["sku_gate"]["sanitized_packaging_hits"], [])
        vi = m["deliveries"]["9:16"]["steps"][0]["prompts_by_engine"]["gemini-pro"]["vi"]
        self.assertIn("bình tĩnh", vi)
        self.assertIn("phòng họp", vi)

    def test_11_avpm_zero_bling_enforced_across_all_5_steps_and_engines(self):
        for avpm_name in ("AVPM", "An Vượng Pharma"):
            for st in STEP_TYPES:
                with self.subTest(brand=avpm_name, step=st):
                    m = compile_preparation_prompts(
                        step_type=st,
                        sku_ref=self.valid_sku.name,
                        brand=avpm_name,
                        base_dir=self.tmp,
                    )
                    self.assertTrue(m["zero_bling_enforced"])
                    self.assertTrue(m["audits"]["avpm_zero_bling_active"])
                    self.assertIn("0% Bling", m["negative_prompt"]["vi"])
                    self.assertIn("0% Bling", m["negative_prompt"]["en"])
                    for ratio_key in ("9:16", "Ngang\\16:9"):
                        step = m["deliveries"][ratio_key]["steps"][0]
                        for eng in ENGINES:
                            self.assertEqual(bling_hits(step["prompts_by_engine"][eng]["vi"]), [])
                            self.assertEqual(bling_hits(step["prompts_by_engine"][eng]["en"]), [])
                            self.assertIn("CHUẨN AVPM", step["prompts_by_engine"][eng]["vi"])

    def test_12_non_avpm_brand_keeps_zero_bling_off(self):
        m = compile_preparation_prompts(step_type="serum_drop", brand="F20 SKANEST", base_dir=self.tmp)
        self.assertFalse(m["zero_bling_enforced"])
        self.assertNotIn("0% Bling", m["negative_prompt"]["en"])
        self.assertNotIn("CHUẨN AVPM", m["deliveries"]["9:16"]["steps"][0]["prompts_by_engine"]["sora"]["vi"])

    def test_13_five_forbidden_black_zones_9x16_validator_and_strict_mode(self):
        self.assertTrue(validate_overlay_rect_9x16(54, 250, 830, 1295)["inside_universal_safe_box"])
        self.assertFalse(validate_overlay_rect_9x16(54, 200, 500, 200)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(54, 1400, 500, 200)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(20, 400, 500, 200)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(600, 300, 440, 200)["valid"])
        self.assertFalse(validate_overlay_rect_9x16(400, 1000, 520, 200)["valid"])

        warn_m = compile_preparation_prompts(
            step_type="pour_powder",
            overlay_rects_9x16=[(500, 1100, 440, 180)],
            base_dir=self.tmp,
        )
        self.assertEqual(len(warn_m["audits"]["safe_zone_9x16_violations"]), 1)
        with self.assertRaisesRegex(ValueError, "Vùng Đen Cấm"):
            compile_preparation_prompts(
                step_type="pour_powder",
                overlay_rects_9x16=[(500, 1100, 440, 180)],
                strict_safe_zone=True,
                base_dir=self.tmp,
            )

    def test_14_dual_aspect_split_9x16_and_ngang_16x9_distinct_prompts(self):
        m = compile_preparation_prompts(step_type="pour_warm_water", sku_ref=self.valid_sku.name, base_dir=self.tmp)
        v = m["deliveries"]["9:16"]
        h = m["deliveries"]["Ngang\\16:9"]
        self.assertEqual((v["width"], v["height"], v["folder"]), (1080, 1920, "."))
        self.assertEqual((h["width"], h["height"], h["folder"]), (1920, 1080, "Ngang"))
        self.assertEqual(v["overlay_safe_zone"]["universal_safe_rect"], {"min_x": 54, "max_x": 884, "min_y": 250, "max_y": 1545})
        self.assertNotIn("overlay_safe_zone", h)
        self.assertNotEqual(v["steps"][0]["prompts_by_engine"]["flow"]["vi"], h["steps"][0]["prompts_by_engine"]["flow"]["vi"])
        self.assertNotEqual(v["steps"][0]["prompts_by_engine"]["flow"]["en"], h["steps"][0]["prompts_by_engine"]["flow"]["en"])

    def test_15_final_filename_standard_yymmdd_and_ngang_paths(self):
        self.assertTrue(validate_final_filename("261129 AVPM 4 bước pha chế chuẩn final.mp4")["valid"])
        self.assertFalse(validate_final_filename("AVPM_PHA_CHE_FINAL.mp4")["valid"])
        self.assertFalse(validate_final_filename("261399 HTPM ngày sai final.mp4")["valid"])
        self.assertFalse(validate_final_filename("261129 HTPM TOAN CHU HOA final.mp4")["valid"])

        m = compile_preparation_prompts(
            brand="AVPM",
            title_vi="pha chế điều kinh 4 bước",
            date_yymmdd="261129",
            base_dir=self.tmp,
        )
        self.assertEqual(m["deliveries"]["9:16"]["relative_path"], "261129 AVPM pha chế điều kinh 4 bước final.mp4")
        self.assertEqual(m["deliveries"]["Ngang\\16:9"]["relative_path"], "Ngang\\261129 AVPM pha chế điều kinh 4 bước final.mp4")

    def test_16_engines_flow_gemini_sora_contracts_and_generate_seconds(self):
        m = compile_preparation_prompts(step_type="stir_dissolve", engine="all", base_dir=self.tmp)
        by_eng = m["deliveries"]["9:16"]["steps"][0]["prompts_by_engine"]
        self.assertEqual(by_eng["flow"]["video_mode"], "reference")
        self.assertEqual(by_eng["flow"]["generate_seconds"], 4)
        self.assertEqual(by_eng["gemini-pro"]["video_mode"], "single-take-prompt")
        self.assertEqual(by_eng["gemini-pro"]["generate_seconds"], 5)
        self.assertEqual(by_eng["sora"]["video_mode"], "continuous-beat-take")
        self.assertEqual(by_eng["sora"]["generate_seconds"], 5)
        self.assertNotEqual(by_eng["flow"]["en"], by_eng["gemini-pro"]["en"])
        self.assertNotEqual(by_eng["gemini-pro"]["en"], by_eng["sora"]["en"])

    def test_17_cli_end_to_end_utf8_atomic_write_and_error_guards(self):
        out = self.tmp / "chuỗi pha chế V25.json"
        proc = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                str(Path(__file__).resolve()),
                "--step-type",
                "pour_powder",
                "--sku-ref",
                self.valid_sku.name,
                "--brand",
                "An Vượng Pharma",
                "--out-prompts-json",
                str(out),
            ],
            cwd=self.tmp,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["selected_steps"], ["pour_powder"])
        self.assertTrue(data["zero_bling_enforced"])
        self.assertTrue(data["requires_sku_attachment"])

        # Refuse missing parent dir or overwriting valid SKU_REF
        for bad_out in (self.tmp / "no_dir" / "out.json", self.valid_sku):
            bad = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(Path(__file__).resolve()),
                    "--step-type",
                    "tear_stick",
                    "--sku-ref",
                    self.valid_sku.name,
                    "--out-prompts-json",
                    str(bad_out),
                ],
                cwd=self.tmp,
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(bad.returncode, 2)

        listed = subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--list-steps"],
            cwd=self.tmp,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual(json.loads(listed.stdout)["total"], 5)

    def test_18_cp1252_console_encoding_resilience(self):
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "cp1252"
        env.pop("PYTHONUTF8", None)
        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--step-type",
                "serum_drop",
                "--brand",
                "An Vượng Pharma",
                "--sku-ref",
                self.valid_sku.name,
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
        self.assertEqual(parsed["selected_steps"], ["serum_drop"])
        self.assertTrue(parsed["zero_bling_enforced"])


def run_self_tests() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(V25PourSplashPowderTests)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    if result.wasSuccessful():
        print("SELF_TEST_OK")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
