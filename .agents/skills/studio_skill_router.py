#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bộ điều phối & kiểm định kho 135 Siêu Kỹ Năng Full Studio V34 Codex Sovereign"""

from __future__ import annotations

import argparse
import concurrent.futures
from dataclasses import dataclass
from pathlib import Path
import py_compile
import re
import subprocess
import sys
import tempfile
import time
import unicodedata


for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors=_stream.errors)


SKILL_STORE = Path(".agents") / "skills_modules"
AFTER_EFFECTS_KEYWORDS = (
    "after effects",
    "after effects 2027",
    "afterfx",
    "ae 2027",
    "ae2027",
    "lossless alpha",
)
AFTER_EFFECTS = Path(
    "C:/Program Files/Adobe/Adobe After Effects 2027/Support Files/AfterFX.exe"
)
IGNORED_DIR_PARTS = {"__pycache__", "node_modules", ".git", ".venv", "venv"}


@dataclass(frozen=True)
class Skill:
    guide: Path
    name: str
    description: str
    scripts: tuple[str, ...]
    templates: tuple[str, ...]

    @property
    def slug(self) -> str:
        return self.guide.parent.name


@dataclass(frozen=True)
class Route:
    priority: int
    skills: tuple[str, ...]
    keywords: tuple[str, ...]


# Kỹ năng đầu xử lý yêu cầu chính. Các mục sau hỗ trợ cùng quy trình.
ROUTES = (
    # --- 4 Siêu Kỹ Năng Mới V8 & V8.5 (#48, #49, #50, #51) ---
    Route(
        164,
        ("canva-brand-autofill-bridge", "agency-client-deliverables", "salon-fnb-bds-brand-factory"),
        (
            "canva csv bulk create",
            "canva bulk create",
            "canva csv",
            "bulk create",
            "canva brand check",
            "canva resize",
            "canva autofill",
            "canva brandkit",
            "canva brand kit",
            "canva_csv_campaign_matrix",
            "canva-brand-autofill-bridge",
            "ma trận csv canva",
            "ma tran csv canva",
            "xuất csv canva",
            "xuat csv canva",
            "autofill canva",
            "canva",
            "1080x1350",
        ),
    ),
    Route(
        163,
        ("zalo-fb-readonly-intel", "an-vuong-daily-autopilot", "agency-client-deliverables"),
        (
            "zalo-fb-readonly-intel",
            "zalo whitelist",
            "zalo_target_ok",
            "kiểm tra zalo",
            "kiem tra zalo",
            "kiểm tra đích zalo",
            "kiem tra dich zalo",
            "check zalo target",
            "check-zalo-target",
            "check zalo",
            "chống nhắn nhầm zalo",
            "chong nhan nham zalo",
            "nhắn tin zalo",
            "nhan tin zalo",
            "gửi zalo",
            "gui zalo",
            "zalo",
            "quét chỉ đọc",
            "quet chi doc",
            "readonly_knowledge_digest",
            "nhật ký cập nhật kiến thức zalo",
            "nhat ky cap nhat kien thuc zalo",
            "bóc tách ctkm",
            "boc tach ctkm",
            "nhóm zalo an vượng",
            "nhom zalo an vuong",
            "droppii an vượng",
            "droppii an vuong",
            "group fb an vượng",
            "group fb an vuong",
            "cộng đồng droppii",
            "cong dong droppii",
            "ct hằng",
            "ct hang",
            "quản lý ms",
            "quan ly ms",
        ),
    ),
    Route(
        161,
        ("ai-video-account-rotator", "phim-ai-flow-prompt", "htpm-k6-master-producer"),
        (
            "ai-video-account-rotator",
            "xoay vòng tài khoản",
            "xoay vong tai khoan",
            "xoay vòng nick",
            "xoay vong nick",
            "xoay vòng ai",
            "xoay vong ai",
            "điều phối tài khoản",
            "dieu phoi tai khoan",
            "tài khoản video ai",
            "tai khoan video ai",
            "quota tài khoản",
            "quota tai khoan",
            "account rotator",
            "quota scheduler",
            "multi_account_quota_scheduler",
            "chia batch tab",
            "gemini web pro",
            "gemini web",
            "u/0..u/9",
            "u0 u9",
            "cạn điểm",
            "can diem",
            "đổi nick",
            "doi nick",
            "capcutvid274",
            "hangndna",
            "chatgpt plus htpm",
            "tạo ảnh 4 tầng",
            "tao anh 4 tang",
            "tạo video 4 tầng",
            "tao video 4 tang",
            "chế độ thành phần flow",
            "flow thanh phan",
            "ingredients flow",
            "sora muse",
        ),
    ),
    Route(
        159,
        ("salon-fnb-bds-brand-factory", "tvc-khong-gian-dich-vu", "podcast-doanh-nhan-bds"),
        (
            "salon-fnb-bds-brand-factory",
            "feel chicken",
            "gà rán",
            "ga ran",
            "skanest",
            "yến sào skanest",
            "yen sao skanest",
            "yến sào",
            "yen sao",
            "f20 skanest",
            "f20 yến",
            "f20 yen",
            "win hair salon",
            "win hair",
            "ms nội thất",
            "ms noi that",
            "minn seii",
            "ms bđs",
            "ms bds",
            "salon fnb",
            "salon f&b",
            "brand factory",
            "thương hiệu đa ngành",
            "thuong hieu da nganh",
            "multi_industry_brand_composer",
            "f&b",
            "fnb",
            "nội thất",
            "noi that",
            "bảng màu ngành",
            "bang mau nganh",
        ),
    ),
    # --- 5 Siêu Nâng Cấp V8.5 Trên Các Kỹ Năng Cốt Lõi ---
    Route(
        158,
        ("capcut-pro-editor", "hyperframes", "hyperframes-cli"),
        (
            "capcut hyperframes bridge",
            "capcut hyperframes",
            "capcut->hyperframes",
            "capcut to hyperframes",
            "capcut sang hyperframes",
            "capcut_to_hyperframes_bridge",
            "chuyển draft sang hyperframes",
            "chuyen draft sang hyperframes",
            "capcut bridge",
        ),
    ),
    Route(
        158,
        ("phim-ai-flow-prompt", "video-qc-auditor", "ai-video-account-rotator"),
        (
            "k4 cast bible",
            "cast bible",
            "k4_character_cast_bible_guard",
            "chống hộp giả",
            "chong hop gia",
            "sku_ref",
            "hồ sơ dna nhân vật",
            "ho so dna nhan vat",
            "khóa nhân vật k4",
            "khoa nhan vat k4",
            "ch-mc",
            "ch-cd",
            "ch-cth",
        ),
    ),
    Route(
        158,
        ("tvc-khong-gian-dich-vu", "salon-fnb-bds-brand-factory", "hyperframes"),
        (
            "tvc showroom kol",
            "tvc showroom",
            "showroom kol",
            "thẻ tên đôi",
            "the ten doi",
            "kol lowerthird",
            "lowerthird",
            "lower third",
            "spatial_tvc_kol_lowerthird_builder",
            "bảng đen vàng fcp",
            "bang den vang fcp",
            "23 màu âm whoosh",
            "23 mau am whoosh",
            "phụ đề 43px",
            "phu de 43px",
        ),
    ),
    Route(
        158,
        ("media-use", "voice-studio-omnivoice-master", "video-qc-auditor"),
        (
            "smart bgm 38dbfs",
            "smart bgm 38 dbfs",
            "smart bgm",
            "38dbfs",
            "38 dbfs",
            "chống đè nhạc nền",
            "chong de nhac nen",
            "subtitle burn",
            "burn ass",
            "gắn phụ đề ass",
            "gan phu de ass",
            "smart_bgm_and_subtitle_burn_v8",
            "sidechain ducking",
            "voice pocket eq",
        ),
    ),
    Route(
        154,
        ("remotion-create", "remotion-best-practices", "remotion-studio"),
        (
            "remotion init",
            "khởi tạo dự án remotion",
            "khoi tao du an remotion",
            "khởi tạo remotion",
            "khoi tao remotion",
            "tạo dự án remotion",
            "tao du an remotion",
            "studio_remotion_project_init",
            "remotion create",
            "new remotion",
            "tạo video remotion",
            "remotion project init",
            "scaffold dự án remotion",
        ),
    ),
    # --- 4 Siêu Kỹ Năng Mới V7 ---
    Route(
        156,
        ("htpm-k6-master-producer", "talking-head-ngoi-ban", "video-qc-auditor"),
        (
            "htpm k6",
            "k6 hang thu",
            "k6 hằng thu",
            "hang thu k6",
            "hằng thu k6",
            "htpm sku",
            "ngoc long hoan",
            "ngọc long hoàn",
            "vien dat hop xanh",
            "viên đặt hộp xanh",
            "romance love",
            "romance vip",
            "gel phu khang",
            "gel phụ khang",
            "dieu kinh ht",
            "điều kinh ht",
            "da day ht",
            "dạ dày ht",
            "lt plus",
            "sp_cutout",
            "htpm_sku_and_delivery_guard",
        ),
    ),
    Route(
        138,
        ("htpm-k6-master-producer", "talking-head-ngoi-ban", "agency-client-deliverables"),
        ("htpm", "hằng thu pharma", "hang thu pharma", "hằng thu", "hang thu", "chị hằng", "chi hang"),
    ),
    Route(
        155,
        ("voice-studio-omnivoice-master", "media-use", "video-qc-auditor"),
        (
            "voice studio",
            "omnivoice",
            "thanh thanh tvc",
            "78ef243f",
            "nhân bản giọng",
            "nhan ban giong",
            "clone giọng",
            "clone giong",
            "căn lưới 24fps",
            "can luoi 24fps",
            "snap 24fps",
            "lưới 24fps",
            "cắt từ lặp",
            "cat tu lap",
            "từ lặp whisper",
            "tu lap whisper",
            "de-repeat",
            "runtimespecsready",
            "vo_24fps_grid_and_de_repeat",
            "tts studio",
            "lồng tiếng",
            "long tieng",
        ),
    ),
    Route(
        154,
        ("dao-ly-storytelling-vf", "voice-studio-omnivoice-master", "video-qc-auditor"),
        (
            "đạo lý",
            "dao ly",
            "storytelling",
            "chữa lành",
            "chua lanh",
            "triết lý sống",
            "triet ly song",
            "chiêm nghiệm",
            "chiem nghiem",
            "hệ thống vf",
            "he thong vf",
            "vf check",
            "vf look",
            "cỡ cảnh",
            "co canh",
            "nhịp thở cảm xúc",
            "non-speech rms",
            "dao_ly_shot_cadence_planner",
            "t tr c",
        ),
    ),
    Route(
        158,
        ("multi-platform-publish-matrix", "video-qc-auditor", "agency-client-deliverables"),
        (
            "xuất bản đa nền tảng",
            "xuat ban da nen tang",
            "publish matrix",
            "ma trận xuất bản",
            "ma tran xuat ban",
            "đăng tiktok",
            "dang tiktok",
            "youtube shorts",
            "facebook reels",
            "tv showroom",
            "phân luồng ngang",
            "phan luong ngang",
            "bàn giao đa kênh",
            "delivery validator",
            "platform delivery",
            "caption hashtags",
            "pre-publish",
            "kiểm định gói xuất bản",
            "platform_delivery_validator",
        ),
    ),
    # --- Sản xuất nội dung, Thương hiệu & Kịch bản ---
    Route(
        150,
        ("phim-ai-flow-prompt", "video-qc-auditor", "hyperframes"),
        (
            "k4",
            "chuyện trong nhà",
            "mẹ chồng nàng dâu",
            "drama gia đình",
            "phim cổ trang",
            "prompt flow",
            "flow prompt",
            "google flow",
            "phim ai",
            "ai short film",
            "flow storyboard",
            "flow_storyboard_compiler",
        ),
    ),
    Route(
        147,
        ("an-vuong-daily-autopilot", "agency-client-deliverables", "video-qc-auditor"),
        ("an vượng", "anvuong", "avpm", "chị hậu", "xoay trang phục", "av protein", "curcumilk", "collamela", "avpm_autopilot_guard"),
    ),
    Route(
        159,
        ("talking-head-ngoi-ban", "htpm-k6-master-producer", "talking-head-v3"),
        (
            "ngồi bàn batch",
            "ngoi ban batch",
            "ngoi ban v8",
            "behind_shoulder_card_generator",
            "14 reels",
            "5 theme variants",
            "edgesweep_gold",
            "lightsweep_emerald",
            "strokeup_ruby",
            "neonnumber_cyan",
            "ringsbg_amber",
            "xòe quạt 3d",
            "xoe quat 3d",
            "lật 3d sau vai",
            "carousel sau lưng",
            "chữ nhấn đỉnh đầu",
            "tắt phụ đề dưới",
        ),
    ),
    Route(
        145,
        ("talking-head-ngoi-ban", "htpm-k6-master-producer", "talking-head-v3"),
        ("ngồi bàn", "behind shoulder", "seated talking head", "desk talking head", "ngoi_ban_v6_validator_and_planner"),
    ),
    Route(
        146,
        ("kobe-motion-talking-head", "hyperframes", "media-use"),
        ("kobe motion", "kobe", "circle pip", "dark cyber", "light pastel saas", "10 kịch bản 3-hook", "plan_10_scripts_3hooks"),
    ),
    Route(
        136,
        ("talking-head-v3", "hyperframes", "video-qc-auditor"),
        ("talking head v3", "bojomi", "split b-roll", "talking_head_v3_master_pipeline"),
    ),
    Route(
        92,
        ("talking-head-v3", "talking-head-ngoi-ban", "hyperframes"),
        ("talking head", "chuyên gia tư vấn", "dược sĩ tư vấn"),
    ),
    Route(
        146,
        ("viet-han-video-ban-hang", "video-qc-auditor", "agency-client-deliverables"),
        ("việt hàn", "thiện trang", "bento y tế", "medical ads", "quảng cáo phòng khám", "11 lufs", "master_ads_loudness_11lufs"),
    ),
    Route(
        152,
        ("tvc-qc-san-pham", "hyperframes", "video-qc-auditor"),
        (
            "tvc sản phẩm",
            "tvc qc sản phẩm",
            "quảng cáo sản phẩm",
            "product tvc",
            "product commercial",
            "silk satin",
            "3d silk-satin",
            "gold glitter bling",
            "beat grid",
            "beat-grid 0.25s",
            "packshot",
            "tvc quảng cáo",
            "endcard bling",
            "tvc factory",
            "tvc full episode",
            "tvc_full_episode_generator",
            "sinh dự án tvc",
            "portal transitions",
            "showcase 3d thành phần",
            "brand end-card",
        ),
    ),
    Route(
        150,
        ("tvc-khong-gian-dich-vu", "salon-fnb-bds-brand-factory", "hyperframes"),
        (
            "tvc dịch vụ",
            "tvc không gian",
            "tvc cơ sở",
            "tvc phòng khám",
            "tvc nhà hàng",
            "service tvc",
            "venue commercial",
            "lut nvenc",
            "nvenc_lut_and_flash_sanitizer",
            "capcut beauty round-trip",
            "khử nháy luma",
        ),
    ),
    Route(
        144,
        ("tvc-khong-gian-dich-vu", "salon-fnb-bds-brand-factory", "tvc-qc-san-pham"),
        ("salon", "spa", "showroom"),
    ),
    Route(132, ("tvc-qc-san-pham", "tvc-khong-gian-dich-vu", "hyperframes"), AFTER_EFFECTS_KEYWORDS),
    Route(
        140,
        ("podcast-doanh-nhan-bds", "media-use", "video-qc-auditor"),
        ("podcast", "bđs", "bất động sản", "doanh nhân", "real estate", "business interview", "băng ngọc", "podcast_bds_pack_builder"),
    ),
    # --- Hậu kỳ, Đồ họa, Phân tích mẫu & Nghiệm thu ---
    Route(
        155,
        ("photoshop-pro-studio", "ps", "tvc-qc-san-pham"),
        (
            "cắt lưới 2x2",
            "cat luoi 2x2",
            "chia lưới 2x2",
            "lưới 2x2",
            "luoi 2x2",
            "quad 2x2",
            "split quad",
            "split-quad",
            "quad_splitter_and_contact_sheet",
            "contact sheet",
            "bảng duyệt ảnh",
            "bang duyet anh",
            "unify-bg",
            "đồng bộ nền 4 mảnh",
            "ảnh lưới 2x2",
        ),
    ),
    Route(
        160,
        ("photoshop-pro-studio", "ps", "brand-kit-cutout-vault"),
        (
            "chữ 3d vàng photoshop",
            "chu 3d vang photoshop",
            "3d gold text photoshop",
            "gold champagne text jsx",
            "silk satin ruby jsx",
            "ps_vietnamese_3d_gold_text_layer_jsx",
            "dodge burn trắng răng",
            "dodge and burn photoshop",
            "trắng răng tự nhiên photoshop",
            "retouch nha khoa việt hàn",
            "ps_editorial_dodge_burn_and_smile_jsx",
            "mood lighting lut photoshop",
            "gobo window shadow photoshop",
            "3d lut color lookup photoshop",
            "ps_commercial_mood_lighting_lut_jsx",
            "in ấn standee bleed cmyk",
            "in an standee bleed cmyk",
            "wobbler nhà thuốc preflight",
            "print bleed 300dpi photoshop",
            "ps_4k_print_bleed_and_cmyk_preflight",
            "camera raw xmp batch",
            "acr batch preset photoshop",
            "smart filter camera raw xmp",
            "ps_camera_raw_batch_xmp_applicator_jsx",
            "hdr nội thất bất động sản photoshop",
            "hdr noi that bat dong san photoshop",
            "window pull photoshop hdr",
            "ms nội thất hdr photoshop",
            "ps_hdr_property_interior_merge_jsx",
            "lọc ảnh workshop sự kiện",
            "loc anh workshop su kien",
            "cull ảnh workshop",
            "contact sheet sự kiện workshop",
            "ps_workshop_event_cull_and_group_grade",
            "chỉnh màu đèn hỗn hợp workshop",
            "chinh mau den hon hop workshop",
            "khử ám tím led workshop",
            "chỉnh ảnh workshop da tự nhiên",
            "ps_workshop_mixed_lighting_skin_fix_jsx",
            "retouch ảnh tập thể workshop",
            "retouch anh tap the workshop",
            "khử bóng trán flash diễn giả",
            "kéo sáng mặt hàng sau workshop",
            "ps_workshop_group_portrait_harmonizer_jsx",
            "bento album workshop collage",
            "ghep album bento workshop",
            "recap collage photoshop",
            "ps_workshop_bento_album_and_recap_collage_jsx",
            "đồng bộ màu keyframe xmp workshop",
            "dong bo mau keyframe xmp workshop",
            "approved keyframe delta matcher",
            "ps_workshop_lightroom_xmp_sync_and_batch_runner",
            "cân bằng da nhiều khuôn mặt workshop",
            "can bang da nhieu khuon mat workshop",
            "ps_workshop_auto_face_skin_zone_calibrator_jsx",
            "exif lens profile distortion ca workshop",
            "bù méo góc rộng khử viền tím led",
            "ps_workshop_exif_lens_profile_correction_jsx",
            "kiểm toán đồng nhất màu album workshop",
            "kiem toan dong nhat mau album workshop",
            "ps_workshop_sequence_consistency_auditor",
            "trang duyệt ảnh before after workshop",
            "proofing split slider workshop",
            "ps_workshop_client_proofing_gallery_builder",
        ),
    ),
    Route(
        160,
        ("ps", "photoshop-pro-studio", "brand-kit-cutout-vault"),
        (
            "ảnh sàn shopee tiktokshop",
            "anh san shopee tiktokshop",
            "shopee listing psd",
            "infographic usp photoshop",
            "ps_shopee_tiktokshop_listing_psd_builder",
            "mockup smart object batch",
            "thay smart object hàng loạt",
            "placedLayerEditContents mockup",
            "ps_perspective_smart_object_mockup_injector",
            "uxp bridge recover modal",
            "photoshop_busy recover",
            "neural filter uxp batchplay",
            "select and mask rìa tóc uxp",
            "ps_uxp_live_workflow_and_recovery",
            "thumbnail a/b 3-hook photoshop",
            "ab variant thumbnail psd",
            "pain desire contrarian thumb",
            "ps_social_thumbnail_ab_variant_generator",
            "dọn vật thừa ảnh workshop mcp",
            "don vat thua anh workshop mcp",
            "xóa chai nước biển exit workshop",
            "xuất 2048px web fullres workshop",
            "ps_event_distraction_cleanup_and_export_mcp",
            "kiểm tra sẵn sàng chỉnh ảnh workshop",
            "kiem tra san sang chinh anh workshop",
            "workshop readiness preflight photoshop",
            "ps_live_test_workshop_readiness_preflight",
            "thẻ tên vip diễn giả",
            "thẻ tên vip diễn giả workshop",
            "the ten vip dien gia workshop",
            "quote card workshop",
            "quote card testimonial workshop",
            "chứng nhận workshop photoshop",
            "ps_workshop_vip_namecard_and_testimonial_jsx",
            "mcp batch chunk checkpoint rollback photoshop",
            "ps_mcp_batch_session_orchestrator_and_rollback",
            "banner recap story highlights standee workshop",
            "ps_workshop_live_banner_and_standee_jsx",
        ),
    ),
    Route(
        160,
        ("brand-kit-cutout-vault", "photoshop-pro-studio", "ps"),
        (
            "tách nền chai thủy tinh defringe",
            "tach nen chai thuy tinh defringe",
            "glass specular cutout photoshop",
            "khử viền nền caro cutout",
            "ps_glass_gloss_and_edge_defringe_jsx",
            "bóng tiếp đất ambient occlusion cutout",
            "bong tiep dat ambient occlusion cutout",
            "natural floor contact shadow jsx",
            "ps_natural_floor_contact_shadow_jsx",
            "ghép ảnh workshop với sản phẩm thật",
            "ghep anh workshop voi san pham that",
            "recap workshop 9:16 16:9 sản phẩm",
            "ps_workshop_stage_product_composite_jsx",
            "kiểm toán alpha sp cutout",
            "vá kênh alpha cutout bị mất",
            "cutout_alpha_repair_and_integrity_auditor",
        ),
    ),
    Route(
        190,
        ("multi-platform-publish-matrix", "photoshop-pro-studio"),
        (
            "caption album workshop zalo oa alt text",
            "workshop_event_album_caption_and_seo_packer",
        ),
    ),
    Route(
        190,
        ("capcut-pro-editor", "photoshop-pro-studio"),
        (
            "slideshow ảnh workshop theo nhịp bpm capcut",
            "capcut_workshop_photo_beat_slideshow_builder",
        ),
    ),
    Route(
        190,
        ("agency-client-deliverables", "photoshop-pro-studio"),
        (
            "bàn giao ảnh workshop web fullres ct hằng",
            "workshop_client_handover_zip_and_link_pack",
        ),
    ),
    Route(
        192,
        ("capcut-pro-editor", "video-qc-auditor"),
        (
            "j cut l cut micro fade",
            "cầu nối j cut l cut",
            "capcut_jcut_lcut_and_micro_fade_timeline_surgeon",
        ),
    ),
    Route(
        192,
        ("studio-multi-brand-voice-and-bgm-mastering-hub", "video-qc-auditor"),
        (
            "đo non speech rms",
            "non speech rms 38 dbfs",
            "chống đè nhạc nền có sẵn",
            "multibrand_non_speech_bgm_detector_and_auto_duck_ffgraph",
        ),
    ),
    Route(
        165,
        ("blender-3d-ai-cinema", "phim-ai-flow-prompt", "tvc-qc-san-pham"),
        (
            "blender-3d-ai-cinema",
            "blender 3d ai cinema",
            "blender 5.3",
            "blender_scene_helper",
            "sân khấu 3d thô blender",
        ),
    ),
    Route(
        145,
        ("photoshop-pro-studio", "ps", "tvc-qc-san-pham"),
        ("psd", "birefnet", "retouch", "retouch ảnh", "cutout ảnh", "icc srgb", "poster 4 nhóm", "ps2026_commercial_batch_studio", "chuẩn hóa cutout"),
    ),
    Route(
        149,
        ("ps", "photoshop-pro-studio"),
        ("generative fill", "generative expand", "firefly", "photoshop mcp", "ps_mcp", "ps_batch", "ps_recipe", "eye_socket_guard", "harmonize", "ps_mcp_recipe_generator"),
    ),
    Route(122, ("ps", "photoshop-pro-studio", "tvc-qc-san-pham"), ("photoshop", "ps", "ps 2026", "photoshop 2026")),
    Route(
        142,
        ("capcut-pro-editor", "video-qc-auditor", "media-use"),
        ("capcut", "draft_content.json", "micro fade", "micro zoom", "draft doctor", "capcut_draft_doctor_and_safezone"),
    ),
    Route(
        142,
        ("premiere-pro-master-editor", "video-qc-auditor", "media-use"),
        ("premiere pro", "premiere", "xmeml", "final cut pro 7 xml", "fcp 7 xml", "premiere_xml_and_qc_bridge"),
    ),
    Route(
        152,
        ("reverse-any-video", "style-sampling", "hyperframes"),
        (
            "reverse video",
            "reverse a video",
            "reverse engineer video",
            "reverse engineer a video",
            "video reverse engineering",
            "phân tích video mẫu",
            "phân tích video tham chiếu",
            "tái tạo video",
            "dựng lại video",
            "video dna",
            "video_dna_reverse_engineer",
            "复刻这个视频",
            "照着这个视频做一个",
        ),
    ),
    Route(
        148,
        ("style-sampling", "reverse-any-video", "hyperframes"),
        (
            "style sampling",
            "theo phong cách",
            "in the style of",
            "sample this style",
            "an episode of",
            "nhân bản dna",
            "nhân bản tập",
            "clone episode",
            "episode dna",
            "episode_dna_cloner",
            "用这个风格做一集",
        ),
    ),
    Route(
        157,
        ("video-qc-auditor", "multi-platform-publish-matrix", "hyperframes"),
        (
            "kiểm duyệt",
            "nghiệm thu video",
            "forensic qc",
            "qc video",
            "video qc",
            "quality control",
            "batch qc",
            "qc_pass.json",
            "forensic_qc_analyzer",
            "kiểm duyệt hàng loạt",
        ),
    ),
    Route(120, ("video-qc-auditor", "hyperframes", "media-use"), ("qc", "forensic")),
    Route(
        130,
        ("media-use", "voice-studio-omnivoice-master", "hyperframes"),
        ("micro sfx", "mix audio", "phối âm", "phối bgm", "audio ducking", "voiceover", "tactile sfx", "studio_audio_sfx_mixer"),
    ),
    # --- HyperFrames, Figma & Trình chiếu ---
    Route(
        144,
        ("figma", "hyperframes", "hyperframes-registry"),
        ("figma", "figma.com", "figma tokens", "design tokens", "brandkit css", "brand-tokens.css", "figma_tokens_to_brandkit"),
    ),
    Route(
        144,
        ("slideshow", "hyperframes", "openai-pptx"),
        ("hyperframes slideshow", "hyperframes present", "presenter mode", "slideshow", "pitch deck", "agency pitch", "slide thuyết trình html", "speaker notes", "agency_pitch_deck_builder"),
    ),
    Route(
        146,
        ("remotion-to-hyperframes", "hyperframes", "remotion-best-practices"),
        ("remotion to hyperframes", "remotion sang hyperframes", "chuyển remotion", "port remotion", "tsx to html", "tsx_to_hf_mapper", "chuyển tsx"),
    ),
    Route(
        142,
        ("hyperframes-cli", "hyperframes", "hyperframes-registry"),
        ("hyperframes cli", "hyperframes check", "hyperframes render", "hyperframes preview", "hyperframes preflight", "render preflight", "kiểm tra trước render", "hyperframes_render_preflight"),
    ),
    Route(
        142,
        ("hyperframes-registry", "hyperframes", "hyperframes-cli"),
        ("hyperframes registry", "hyperframes add", "hyperframes catalog", "crt scanlines", "kho 448", "448 hiệu ứng", "offline pack", "liquid glass", "fcp pack", "offline_pack_finder"),
    ),
    Route(102, ("hyperframes", "hyperframes-cli", "hyperframes-registry"), ("hyperframes", "html stage", "sân khấu html", "hyperframes_stage_auditor")),
    # --- Remotion Suite (14 skills) ---
    Route(
        138,
        ("remotion-captions", "remotion-best-practices", "remotion-markup"),
        ("remotion captions", "remotion subtitle", "phụ đề remotion", "word glow", "phụ đề phát sáng", "remotion_word_glow_builder"),
    ),
    Route(134, ("remotion-create", "remotion-best-practices", "remotion-studio"), ("remotion create", "new remotion", "tạo video remotion")),
    Route(134, ("remotion-docs", "remotion-best-practices", "remotion-markup"), ("remotion docs", "remotion documentation", "tài liệu remotion")),
    Route(
        148,
        ("remotion-interactivity", "remotion-saas", "remotion-best-practices"),
        (
            "remotion interactivity",
            "interactive remotion",
            "remotion player",
            "interactive player",
            "hotspot",
            "thẻ sku khi dừng",
            "the sku khi dung",
            "pause sku",
            "nút nhảy mốc cảnh",
            "nut nhay moc canh",
            "interactive_player_hotspot_builder",
            "zod schema",
            "video tương tác",
            "video tuong tac",
        ),
    ),
    Route(134, ("remotion-license", "remotion-docs", "remotion-saas"), ("remotion license", "remotion pricing", "giấy phép remotion")),
    Route(
        148,
        ("remotion-maps", "remotion-markup", "remotion-best-practices"),
        (
            "remotion maps",
            "remotion map",
            "bản đồ remotion",
            "ban do remotion",
            "bản đồ 3d",
            "ban do 3d",
            "3d map flyover",
            "vietnam map",
            "bản đồ việt nam",
            "ban do viet nam",
            "flyover",
            "vietnam_3d_map_flyover_builder",
            "geojson",
            "maplibre",
            "mapbox",
            "maptiler",
            "cesiumjs",
        ),
    ),
    Route(
        148,
        ("remotion-markup", "remotion-best-practices", "remotion-studio"),
        (
            "remotion markup",
            "remotion effects",
            "remotion animation",
            "remotion physics",
            "physics remotion",
            "vật lý lớp phủ",
            "vat ly lop phu",
            "overlay physics",
            "overlay_physics_tsx_presets",
            "tsx presets",
            "iris circle wipe",
            "iris-pip",
            "thread-line follow",
            "thread-follow",
            "gravity particles",
            "landing ripple",
            "5-stop specular",
            "specular-5stop",
            "drop-bounce",
            "bidirectional blur-focus",
        ),
    ),
    Route(134, ("remotion-multimedia", "remotion-render", "remotion-best-practices"), ("mediabunny", "remotion multimedia")),
    Route(
        148,
        ("remotion-render", "remotion-studio", "remotion-best-practices"),
        (
            "remotion render",
            "render remotion",
            "xuất video remotion",
            "xuat video remotion",
            "nvenc remotion",
            "remotion nvenc",
            "h264_nvenc remotion",
            "remotion gpu",
            "nvenc_remotion_render_guard",
            "prores 4444",
            "webm alpha",
            "alpha channel",
            "trong suốt remotion",
        ),
    ),
    Route(134, ("remotion-saas", "remotion-interactivity", "remotion-best-practices"), ("remotion saas", "app remotion")),
    Route(134, ("remotion-studio", "remotion-render", "remotion-best-practices"), ("remotion studio", "remotion preview", "xem trước remotion")),
    Route(134, ("remotion-upgrade", "remotion-docs", "remotion-best-practices"), ("remotion upgrade", "upgrade remotion", "nâng cấp remotion")),
    Route(
        150,
        ("remotion-best-practices", "remotion-create", "remotion-studio"),
        ("remotion safezone", "remotion scaffold", "remotion 9:16", "blur-focus remotion", "drop-bounce remotion", "remotion_safezone_scaffold"),
    ),
    Route(104, ("remotion-best-practices", "remotion-create", "remotion-studio"), ("remotion",)),
    # --- Văn phòng, Tài chính, Hợp đồng & Mẫu ---
    Route(
        160,
        ("agency-client-deliverables", "openai-xlsx", "openai-docx"),
        ("media plan", "agency pack", "bàn giao chiến dịch", "campaign handoff", "kế hoạch chiến dịch", "báo cáo nghiệm thu", "media planning", "kế hoạch 3-hook", "bộ bàn giao", "build_agency_pack"),
    ),
    Route(
        134,
        ("openai-xlsx", "agency-client-deliverables", "openai-docx"),
        ("xlsx", "xls", "csv", "tsv", "spreadsheet", "google sheets", "bảng tính", "excel", "ngân sách ads", "roas", "tồn kho sku", "lịch sản xuất video", "kpi studio", "studio_kpi_financial_sheet"),
    ),
    Route(
        146,
        ("openai-excel-live", "openai-xlsx", "agency-client-deliverables"),
        ("excel live", "excel đang mở", "excel đang hoạt động", "open excel workbook", "excel add-in"),
    ),
    Route(
        132,
        ("openai-docx", "openai-pdf", "openai-template-creator"),
        ("docx", "microsoft word", "word", "google docs", "redline", "hợp đồng", "báo giá", "kịch bản 3 cột", "kịch bản quay dựng", "client_contract_and_script_docx"),
    ),
    Route(
        162,
        ("openai-pdf", "video-qc-auditor", "openai-docx"),
        (
            "biên bản nghiệm thu pdf",
            "bien ban nghiem thu pdf",
            "qc certificate",
            "chứng nhận qc pdf",
            "chung nhan qc pdf",
            "pdf từ qc_pass",
            "pdf tu qc pass",
            "xuất pdf nghiệm thu",
            "xuat pdf nghiem thu",
            "qc_certificate_pdf_exporter",
        ),
    ),
    Route(
        134,
        ("openai-pdf", "openai-docx", "video-qc-auditor"),
        ("pdf", "acroform", "poppler"),
    ),
    Route(
        134,
        ("openai-pptx", "slideshow", "openai-template-creator"),
        ("pptx", "powerpoint", "google slides", "presentation", "slide deck", "bài thuyết trình", "storyboard pptx", "campaign_storyboard_pptx_builder"),
    ),
    Route(
        150,
        ("openai-template-creator", "openai-docx", "openai-pptx"),
        ("template skill", "tạo skill mẫu", "reusable template", "mẫu tái sử dụng", "create-template-skill"),
    ),
)


# 43/43 điểm khởi chạy Python cho toàn bộ kỹ năng có scripts/*.py (V6/V7/V8/V8.5).
PYTHON_ENTRY_POINTS = {
    "agency-client-deliverables": ("build_agency_pack.py", "--self-test"),
    "ai-video-account-rotator": ("multi_account_quota_scheduler.py", "--self-test"),
    "an-vuong-daily-autopilot": ("avpm_autopilot_guard.py", "--self-test"),
    "canva-brand-autofill-bridge": ("canva_csv_campaign_matrix.py", "--self-test"),
    "capcut-pro-editor": ("capcut_draft_doctor_and_safezone.py", "--self-test"),
    "dao-ly-storytelling-vf": ("dao_ly_shot_cadence_planner.py", "--self-test"),
    "figma": ("figma_tokens_to_brandkit.py", "--self-test"),
    "blender-3d-ai-cinema": ("blender_scene_helper.py", "--self-test"),
    "htpm-k6-master-producer": ("htpm_sku_and_delivery_guard.py", "--self-test"),
    "hyperframes": ("hyperframes_stage_auditor.py", "--self-test"),
    "hyperframes-cli": ("hyperframes_render_preflight.py", "--self-test"),
    "hyperframes-registry": ("offline_pack_finder.py", "--self-test"),
    "kobe-motion-talking-head": ("plan_10_scripts_3hooks.py", "--topic", "Video tư vấn"),
    "media-use": ("studio_audio_sfx_mixer.py", "--self-test"),
    "multi-platform-publish-matrix": ("platform_delivery_validator.py", "--self-test"),
    "openai-docx": ("client_contract_and_script_docx.py", "--self-test"),
    "openai-pdf": ("qc_certificate_pdf_exporter.py", "--self-test"),
    "openai-pptx": ("campaign_storyboard_pptx_builder.py", "--self-test"),
    "openai-xlsx": ("studio_kpi_financial_sheet.py", "--self-test"),
    "phim-ai-flow-prompt": ("flow_storyboard_compiler.py", "--help"),
    "photoshop-pro-studio": ("ps2026_commercial_batch_studio.py", "--self-test"),
    "podcast-doanh-nhan-bds": ("podcast_bds_pack_builder.py", "--self-test"),
    "premiere-pro-master-editor": ("premiere_xml_and_qc_bridge.py", "--self-test"),
    "ps": ("ps_mcp_recipe_generator.py", "--self-test"),
    "remotion-best-practices": ("remotion_safezone_scaffold.py", "--self-test"),
    "remotion-captions": ("remotion_word_glow_builder.py", "--self-test"),
    "remotion-create": ("studio_remotion_project_init.py", "--self-test"),
    "remotion-interactivity": ("interactive_player_hotspot_builder.py", "--self-test"),
    "remotion-maps": ("vietnam_3d_map_flyover_builder.py", "--self-test"),
    "remotion-markup": ("overlay_physics_tsx_presets.py", "--self-test"),
    "remotion-render": ("nvenc_remotion_render_guard.py", "--self-test"),
    "remotion-to-hyperframes": ("tsx_to_hf_mapper.py", "--self-test"),
    "reverse-any-video": ("video_dna_reverse_engineer.py", "--self-test"),
    "salon-fnb-bds-brand-factory": ("multi_industry_brand_composer.py", "--self-test"),
    "slideshow": ("agency_pitch_deck_builder.py", "--self-test"),
    "style-sampling": ("episode_dna_cloner.py", "--self-test"),
    "talking-head-ngoi-ban": ("ngoi_ban_v6_validator_and_planner.py", "--episode", "1"),
    "talking-head-v3": ("talking_head_v3_master_pipeline.py", "--self-test"),
    "tvc-khong-gian-dich-vu": ("nvenc_lut_and_flash_sanitizer.py", "--self-test"),
    "tvc-qc-san-pham": ("tvc_full_episode_generator.py", "--self-test"),
    "video-qc-auditor": ("forensic_qc_analyzer.py", "--self-test"),
    "viet-han-video-ban-hang": ("master_ads_loudness_11lufs.py", "--help"),
    "voice-studio-omnivoice-master": ("vo_24fps_grid_and_de_repeat.py", "--self-test"),
    "zalo-fb-readonly-intel": ("readonly_knowledge_digest.py", "--self-test"),
}


# Chuyển nhánh theo ngữ cảnh cho các kỹ năng có cả script V6/V7 và công cụ chuyên sâu V8/V8.5.
CONTEXT_ENTRY_POINTS: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    (
        "capcut-pro-editor",
        (
            "capcut hyperframes bridge",
            "capcut hyperframes",
            "capcut->hyperframes",
            "capcut to hyperframes",
            "capcut sang hyperframes",
            "capcut_to_hyperframes_bridge",
            "chuyển draft sang hyperframes",
            "chuyen draft sang hyperframes",
            "capcut bridge",
        ),
        ("capcut_to_hyperframes_bridge.py", "--self-test"),
    ),
    (
        "phim-ai-flow-prompt",
        (
            "k4 cast bible",
            "cast bible",
            "k4_character_cast_bible_guard",
            "chống hộp giả",
            "chong hop gia",
            "sku_ref",
            "hồ sơ dna nhân vật",
            "ho so dna nhan vat",
            "khóa nhân vật k4",
            "khoa nhan vat k4",
            "ch-mc",
            "ch-cd",
            "ch-cth",
        ),
        ("k4_character_cast_bible_guard.py", "--self-test"),
    ),
    (
        "tvc-khong-gian-dich-vu",
        (
            "tvc showroom kol",
            "tvc showroom",
            "showroom kol",
            "thẻ tên đôi",
            "the ten doi",
            "kol lowerthird",
            "lowerthird",
            "lower third",
            "spatial_tvc_kol_lowerthird_builder",
            "bảng đen vàng fcp",
            "bang den vang fcp",
            "23 màu âm whoosh",
            "23 mau am whoosh",
            "phụ đề 43px",
            "phu de 43px",
        ),
        ("spatial_tvc_kol_lowerthird_builder.py", "--self-test"),
    ),
    (
        "media-use",
        (
            "smart bgm 38dbfs",
            "smart bgm 38 dbfs",
            "smart bgm",
            "38dbfs",
            "38 dbfs",
            "non speech rms",
            "chống đè nhạc nền",
            "chong de nhac nen",
            "subtitle burn",
            "burn ass",
            "gắn phụ đề ass",
            "gan phu de ass",
            "smart_bgm_and_subtitle_burn_v8",
            "sidechain ducking",
            "voice pocket eq",
        ),
        ("smart_bgm_and_subtitle_burn_v8.py", "--self-test"),
    ),
    (
        "talking-head-ngoi-ban",
        (
            "ngồi bàn batch",
            "ngoi ban batch",
            "ngoi ban v8",
            "behind_shoulder_card_generator",
            "14 reels",
            "5 theme variants",
            "edgesweep_gold",
            "lightsweep_emerald",
            "strokeup_ruby",
            "neonnumber_cyan",
            "ringsbg_amber",
            "xòe quạt 3d",
            "xoe quat 3d",
            "lật 3d sau vai",
            "carousel sau lưng",
            "chữ nhấn đỉnh đầu",
            "tắt phụ đề dưới",
        ),
        ("behind_shoulder_card_generator.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "lọc ảnh workshop sự kiện",
            "loc anh workshop su kien",
            "cull ảnh workshop",
            "contact sheet sự kiện workshop",
            "ps_workshop_event_cull_and_group_grade",
        ),
        ("ps_workshop_event_cull_and_group_grade.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "cắt lưới 2x2",
            "cat luoi 2x2",
            "chia lưới 2x2",
            "lưới 2x2",
            "luoi 2x2",
            "quad 2x2",
            "split quad",
            "split-quad",
            "quad_splitter_and_contact_sheet",
            "contact sheet",
            "bảng duyệt ảnh",
            "bang duyet anh",
            "unify-bg",
            "đồng bộ nền 4 mảnh",
            "ảnh lưới 2x2",
        ),
        ("quad_splitter_and_contact_sheet.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "chữ 3d vàng photoshop",
            "chu 3d vang photoshop",
            "3d gold text photoshop",
            "gold champagne text jsx",
            "silk satin ruby jsx",
            "ps_vietnamese_3d_gold_text_layer_jsx",
        ),
        ("ps_vietnamese_3d_gold_text_layer_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "dodge burn trắng răng",
            "dodge and burn photoshop",
            "trắng răng tự nhiên photoshop",
            "retouch nha khoa việt hàn",
            "ps_editorial_dodge_burn_and_smile_jsx",
        ),
        ("ps_editorial_dodge_burn_and_smile_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "mood lighting lut photoshop",
            "gobo window shadow photoshop",
            "3d lut color lookup photoshop",
            "ps_commercial_mood_lighting_lut_jsx",
        ),
        ("ps_commercial_mood_lighting_lut_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "in ấn standee bleed cmyk",
            "in an standee bleed cmyk",
            "wobbler nhà thuốc preflight",
            "print bleed 300dpi photoshop",
            "ps_4k_print_bleed_and_cmyk_preflight",
        ),
        ("ps_4k_print_bleed_and_cmyk_preflight.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "camera raw xmp batch",
            "acr batch preset photoshop",
            "smart filter camera raw xmp",
            "ps_camera_raw_batch_xmp_applicator_jsx",
        ),
        ("ps_camera_raw_batch_xmp_applicator_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "hdr nội thất bất động sản photoshop",
            "hdr noi that bat dong san photoshop",
            "window pull photoshop hdr",
            "ms nội thất hdr photoshop",
            "ps_hdr_property_interior_merge_jsx",
        ),
        ("ps_hdr_property_interior_merge_jsx.py", "--self-test"),
    ),
    (
        "ps",
        (
            "ảnh sàn shopee tiktokshop",
            "anh san shopee tiktokshop",
            "shopee listing psd",
            "infographic usp photoshop",
            "ps_shopee_tiktokshop_listing_psd_builder",
        ),
        ("ps_shopee_tiktokshop_listing_psd_builder.py", "--self-test"),
    ),
    (
        "ps",
        (
            "mockup smart object batch",
            "thay smart object hàng loạt",
            "placedLayerEditContents mockup",
            "ps_perspective_smart_object_mockup_injector",
        ),
        ("ps_perspective_smart_object_mockup_injector.py", "--self-test"),
    ),
    (
        "ps",
        (
            "uxp bridge recover modal",
            "photoshop_busy recover",
            "neural filter uxp batchplay",
            "select and mask rìa tóc uxp",
            "ps_uxp_live_workflow_and_recovery",
        ),
        ("ps_uxp_live_workflow_and_recovery.py", "--self-test"),
    ),
    (
        "ps",
        (
            "thumbnail a/b 3-hook photoshop",
            "ab variant thumbnail psd",
            "pain desire contrarian thumb",
            "ps_social_thumbnail_ab_variant_generator",
        ),
        ("ps_social_thumbnail_ab_variant_generator.py", "--self-test"),
    ),
    (
        "brand-kit-cutout-vault",
        (
            "tách nền chai thủy tinh defringe",
            "tach nen chai thuy tinh defringe",
            "glass specular cutout photoshop",
            "khử viền nền caro cutout",
            "ps_glass_gloss_and_edge_defringe_jsx",
        ),
        ("ps_glass_gloss_and_edge_defringe_jsx.py", "--self-test"),
    ),
    (
        "brand-kit-cutout-vault",
        (
            "bóng tiếp đất ambient occlusion cutout",
            "bong tiep dat ambient occlusion cutout",
            "natural floor contact shadow jsx",
            "ps_natural_floor_contact_shadow_jsx",
        ),
        ("ps_natural_floor_contact_shadow_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "chỉnh màu đèn hỗn hợp workshop",
            "chinh mau den hon hop workshop",
            "khử ám tím led workshop",
            "chỉnh ảnh workshop da tự nhiên",
            "ps_workshop_mixed_lighting_skin_fix_jsx",
        ),
        ("ps_workshop_mixed_lighting_skin_fix_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "retouch ảnh tập thể workshop",
            "retouch anh tap the workshop",
            "khử bóng trán flash diễn giả",
            "kéo sáng mặt hàng sau workshop",
            "ps_workshop_group_portrait_harmonizer_jsx",
        ),
        ("ps_workshop_group_portrait_harmonizer_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "bento album workshop collage",
            "ghep album bento workshop",
            "recap collage photoshop",
            "ps_workshop_bento_album_and_recap_collage_jsx",
        ),
        ("ps_workshop_bento_album_and_recap_collage_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "đồng bộ màu keyframe xmp workshop",
            "dong bo mau keyframe xmp workshop",
            "approved keyframe delta matcher",
            "ps_workshop_lightroom_xmp_sync_and_batch_runner",
        ),
        ("ps_workshop_lightroom_xmp_sync_and_batch_runner.py", "--self-test"),
    ),
    (
        "ps",
        (
            "dọn vật thừa ảnh workshop mcp",
            "don vat thua anh workshop mcp",
            "xóa chai nước biển exit workshop",
            "xuất 2048px web fullres workshop",
            "ps_event_distraction_cleanup_and_export_mcp",
        ),
        ("ps_event_distraction_cleanup_and_export_mcp.py", "--self-test"),
    ),
    (
        "ps",
        (
            "kiểm tra sẵn sàng chỉnh ảnh workshop",
            "kiem tra san sang chinh anh workshop",
            "workshop readiness preflight photoshop",
            "ps_live_test_workshop_readiness_preflight",
        ),
        ("ps_live_test_workshop_readiness_preflight.py", "--self-test"),
    ),
    (
        "ps",
        (
            "thẻ tên vip diễn giả",
            "thẻ tên vip diễn giả workshop",
            "the ten vip dien gia workshop",
            "quote card workshop",
            "quote card testimonial workshop",
            "chứng nhận workshop photoshop",
            "ps_workshop_vip_namecard_and_testimonial_jsx",
        ),
        ("ps_workshop_vip_namecard_and_testimonial_jsx.py", "--self-test"),
    ),
    (
        "brand-kit-cutout-vault",
        (
            "ghép ảnh workshop với sản phẩm thật",
            "ghep anh workshop voi san pham that",
            "recap workshop 9:16 16:9 sản phẩm",
            "ps_workshop_stage_product_composite_jsx",
        ),
        ("ps_workshop_stage_product_composite_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "cân bằng da nhiều khuôn mặt workshop",
            "can bang da nhieu khuon mat workshop",
            "ps_workshop_auto_face_skin_zone_calibrator_jsx",
        ),
        ("ps_workshop_auto_face_skin_zone_calibrator_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "exif lens profile distortion ca workshop",
            "bù méo góc rộng khử viền tím led",
            "ps_workshop_exif_lens_profile_correction_jsx",
        ),
        ("ps_workshop_exif_lens_profile_correction_jsx.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "kiểm toán đồng nhất màu album workshop",
            "kiem toan dong nhat mau album workshop",
            "ps_workshop_sequence_consistency_auditor",
        ),
        ("ps_workshop_sequence_consistency_auditor.py", "--self-test"),
    ),
    (
        "photoshop-pro-studio",
        (
            "trang duyệt ảnh before after workshop",
            "proofing split slider workshop",
            "ps_workshop_client_proofing_gallery_builder",
        ),
        ("ps_workshop_client_proofing_gallery_builder.py", "--self-test"),
    ),
    (
        "ps",
        (
            "mcp batch chunk checkpoint rollback photoshop",
            "ps_mcp_batch_session_orchestrator_and_rollback",
        ),
        ("ps_mcp_batch_session_orchestrator_and_rollback.py", "--self-test"),
    ),
    (
        "ps",
        (
            "banner recap story highlights standee workshop",
            "ps_workshop_live_banner_and_standee_jsx",
        ),
        ("ps_workshop_live_banner_and_standee_jsx.py", "--self-test"),
    ),
    (
        "brand-kit-cutout-vault",
        (
            "kiểm toán alpha sp cutout",
            "vá kênh alpha cutout bị mất",
            "cutout_alpha_repair_and_integrity_auditor",
        ),
        ("cutout_alpha_repair_and_integrity_auditor.py", "--self-test"),
    ),
    (
        "multi-platform-publish-matrix",
        (
            "caption album workshop zalo oa alt text",
            "workshop_event_album_caption_and_seo_packer",
        ),
        ("workshop_event_album_caption_and_seo_packer.py", "--self-test"),
    ),
    (
        "capcut-pro-editor",
        (
            "slideshow ảnh workshop theo nhịp bpm capcut",
            "capcut_workshop_photo_beat_slideshow_builder",
        ),
        ("capcut_workshop_photo_beat_slideshow_builder.py", "--self-test"),
    ),
    (
        "agency-client-deliverables",
        (
            "bàn giao ảnh workshop web fullres ct hằng",
            "workshop_client_handover_zip_and_link_pack",
        ),
        ("workshop_client_handover_zip_and_link_pack.py", "--self-test"),
    ),
    (
        "capcut-pro-editor",
        (
            "j cut l cut micro fade",
            "cầu nối j cut l cut",
            "capcut_jcut_lcut_and_micro_fade_timeline_surgeon",
        ),
        ("capcut_jcut_lcut_and_micro_fade_timeline_surgeon.py", "--self-test"),
    ),
    (
        "studio-multi-brand-voice-and-bgm-mastering-hub",
        (
            "đo non speech rms",
            "non speech rms 38 dbfs",
            "chống đè nhạc nền có sẵn",
            "multibrand_non_speech_bgm_detector_and_auto_duck_ffgraph",
        ),
        ("multibrand_non_speech_bgm_detector_and_auto_duck_ffgraph.py", "--self-test"),
    ),
)


REQUIRED_V7_SCRIPTS = (
    "htpm-k6-master-producer/scripts/htpm_sku_and_delivery_guard.py",
    "voice-studio-omnivoice-master/scripts/vo_24fps_grid_and_de_repeat.py",
    "dao-ly-storytelling-vf/scripts/dao_ly_shot_cadence_planner.py",
    "multi-platform-publish-matrix/scripts/platform_delivery_validator.py",
    "remotion-best-practices/scripts/remotion_safezone_scaffold.py",
    "remotion-captions/scripts/remotion_word_glow_builder.py",
    "ps/scripts/ps_mcp_recipe_generator.py",
    "figma/scripts/figma_tokens_to_brandkit.py",
    "hyperframes-registry/scripts/offline_pack_finder.py",
    "slideshow/scripts/agency_pitch_deck_builder.py",
    "openai-xlsx/scripts/studio_kpi_financial_sheet.py",
    "openai-pdf/scripts/qc_certificate_pdf_exporter.py",
    "openai-docx/scripts/client_contract_and_script_docx.py",
    "openai-pptx/scripts/campaign_storyboard_pptx_builder.py",
    "hyperframes-cli/scripts/hyperframes_render_preflight.py",
    "remotion-to-hyperframes/scripts/tsx_to_hf_mapper.py",
    "style-sampling/scripts/episode_dna_cloner.py",
)

REQUIRED_V8_SCRIPTS = (
    "salon-fnb-bds-brand-factory/scripts/multi_industry_brand_composer.py",
    "ai-video-account-rotator/scripts/multi_account_quota_scheduler.py",
    "zalo-fb-readonly-intel/scripts/readonly_knowledge_digest.py",
    "remotion-render/scripts/nvenc_remotion_render_guard.py",
    "remotion-maps/scripts/vietnam_3d_map_flyover_builder.py",
    "remotion-markup/scripts/overlay_physics_tsx_presets.py",
    "remotion-interactivity/scripts/interactive_player_hotspot_builder.py",
    "tvc-qc-san-pham/scripts/tvc_full_episode_generator.py",
    "talking-head-ngoi-ban/scripts/behind_shoulder_card_generator.py",
    "photoshop-pro-studio/scripts/quad_splitter_and_contact_sheet.py",
)

REQUIRED_V85_SCRIPTS = (
    "canva-brand-autofill-bridge/scripts/canva_csv_campaign_matrix.py",
    "capcut-pro-editor/scripts/capcut_to_hyperframes_bridge.py",
    "phim-ai-flow-prompt/scripts/k4_character_cast_bible_guard.py",
    "tvc-khong-gian-dich-vu/scripts/spatial_tvc_kol_lowerthird_builder.py",
    "media-use/scripts/smart_bgm_and_subtitle_burn_v8.py",
    "remotion-create/scripts/studio_remotion_project_init.py",
)

EXPECTED_MIN_SKILLS = 135
EXPECTED_MIN_SELF_TEST_SCRIPTS = 250

# Tự động mở rộng định tuyến & entry point cho toàn bộ kỹ năng V9 -> V28 Omega Sovereign
_V28_AUTO_ENTRIES = {'after-effects-2027-jsx-studio': ('ae2027_3d_camera_rig_and_dof_jsx_generator.py', '--self-test'), 'agency-ad-account-appeal-and-policy-shield': ('ad_rejection_rootcause_and_appeal_drafter.py', '--self-test'), 'agency-client-deliverables': ('build_agency_pack.py', '--self-test'), 'ai-video-account-rotator': ('brave_cdp_tab_pool_load_balancer.py', '--self-test'), 'an-vuong-daily-autopilot': ('avpm_4powder_water_temp_and_dosage_card.py', '--self-test'), 'automotive-showroom-delivery-film-director': ('car_interior_cockpit_macro_and_spec_hud_stage.py', '--self-test'), 'b2b-corporate-profile-and-factory-pitch-film': ('corporate_kpi_counter_and_milestone_3d_stage.py', '--self-test'), 'b2b-distributor-dealer-recruitment-video': ('dealer_policy_tier_and_factory_trust_builder.py', '--self-test'), 'beauty-salon-hair-color-balayage-tvc': ('hair_color_palette_swing_and_shine_grade_stage.py', '--self-test'), 'before-after-compliant-transformation-studio': ('compliant_progress_timeline_stage_builder.py', '--self-test'), 'bone-joint-calcium-senior-care-director': ('joint_cartilage_cushion_and_senior_subtitle_stage.py', '--self-test'), 'brand-documentary-anniversary-film-director': ('brand_milestone_timeline_and_vision_film.py', '--self-test'), 'brand-kit-cutout-vault': ('brand_vault_inspector.py', '--self-test'), 'canva-brand-autofill-bridge': ('canva_brand_compliance_preupload_checker.py', '--self-test'), 'capcut-pro-editor': ('capcut_audio_ducking_and_sfx_track_builder.py', '--self-test'), 'cardiovascular-blood-flow-omega3-coq10-director': ('lipid_balance_diet_checklist_and_doctor_note_card.py', '--self-test'), 'client-feedback-timecode-revision-engine': ('timecode_comment_to_patch_plan.py', '--self-test'), 'coffee-tea-bakery-artisan-beverage-reels': ('espresso_crema_pour_foley_and_menu_board_stage.py', '--self-test'), 'crisis-pr-brand-trust-shield-director': ('anti_counterfeit_qr_and_seal_guide_card.py', '--self-test'), 'customer-retention-crm-video-gift-card': ('personalized_vip_care_video_script_generator.py', '--self-test'), 'customer-unboxing-asmr-sensory-director': ('asmr_foley_trigger_grid_and_first_impression_hook.py', '--self-test'), 'dao-ly-storytelling-vf': ('dao_ly_shot_cadence_planner.py', '--self-test'), 'dental-orthodontic-smile-journey-studio': ('dental_3d_arch_and_treatment_roadmap_builder.py', '--self-test'), 'derma-cosmetic-cellular-3d-visualizer': ('cellular_layer_absorption_svg_stage.py', '--self-test'), 'digestive-stomach-reflux-visual-director': ('late_night_meal_and_stomach_comfort_diary_stage.py', '--self-test'), 'ecommerce-product-360-spin-and-zoom-card': ('package_dimension_and_box_contents_unfolder.py', '--self-test'), 'event-gala-award-led-backdrop-architect': ('event_countdown_opener_and_agenda_stage.py', '--self-test'), 'eye-vision-blue-light-lutein-care-director': ('rule_20_20_20_eye_break_timer_and_office_hook.py', '--self-test'), 'facebook-reels-andromeda-ads-architect': ('andromeda_10variant_creative_diversifier.py', '--self-test'), 'fashion-lookbook-editorial-reels-studio': ('chi_hau_avpm_daily_style_rotator_and_fabric_callout.py', '--self-test'), 'figma': ('figma_autolayout_to_safezone_flex_css.py', '--self-test'), 'fitness-gym-protein-nutrition-reels': ('av_protein_4step_shaker_and_amino_comparison_card.py', '--self-test'), 'flash-sale-livestream-countdown-promo-engine': ('double_day_11_11_12_12_voucher_stack_stage.py', '--self-test'), 'fnb-culinary-macro-tvc-director': ('combo_menu_price_drop_bounce_and_steam_sfx_plan.py', '--self-test'), 'franchise-chain-store-grand-opening-director': ('grand_opening_ribbon_and_foot_traffic_reel.py', '--self-test'), 'google-drive-two-way-sync': ('drive_home_updater.py', '--self-test'), 'hair-loss-scalp-follicle-recovery-studio': ('comb_shedding_count_and_biotin_keratin_card.py', '--self-test'), 'htpm-k6-master-producer': ('htpm_cross_sell_combo_routine_planner.py', '--self-test'), 'hyperframes': ('gsap_physics_curve_library.py', '--self-test'), 'hyperframes-cli': ('hf_audio_track_sync_and_loudness_muxer.py', '--self-test'), 'hyperframes-registry': ('fx448_brand_safe_catalog_searcher.py', '--self-test'), 'immune-respiratory-throat-seasonal-shield': ('aircon_office_vs_rainy_commute_throat_routine.py', '--self-test'), 'infinite-canvas-parallel-studio': ('batch_asset_naming_and_checksum_router.py', '--self-test'), 'k4-chuyen-trong-nha-director': ('k4_climax_reversal_beat_timer.py', '--self-test'), 'kids-education-english-center-enrollment-reels': ('class_demo_parent_trust_and_scholarship_card.py', '--self-test'), 'kobe-motion-talking-head': ('kobe_full_scene_packager_and_auditor.py', '--self-test'), 'koc-kol-booking-and-review-director': ('koc_brief_and_footage_qc_scorer.py', '--self-test'), 'liver-detox-cooling-herbal-tea-director': ('hepatic_heat_relief_and_herbal_infusion_stage.py', '--self-test'), 'livestream-highlight-reels-clipper': ('host_energy_and_chat_spike_correlator.py', '--self-test'), 'lut-color-grading-harmonizer': ('capcut_beauty_color_lut_extractor.py', '--self-test'), 'luxury-interior-architecture-film-studio': ('floorplan_2d_walkthrough_radar_overlay.py', '--self-test'), 'maternal-postpartum-wellness-content-guard': ('mom_daily_selfcare_schedule_infographic.py', '--self-test'), 'media-use': ('bgm_two_half_cmajor_harmonic_splicer.py', '--self-test'), 'medical-clinic-patient-journey-director': ('clinic_doctor_consultation_storyboarder.py', '--self-test'), 'men-vitality-urology-discreet-marketing': ('discreet_packaging_and_couple_harmony_hook_matrix.py', '--self-test'), 'metabolic-blood-sugar-weight-balance-director': ('glycemic_meal_order_and_weight_balance_stage.py', '--self-test'), 'mini-course-edtech-microlearning-studio': ('chapter_quiz_recap_and_key_takeaway_card_stage.py', '--self-test'), 'multi-platform-publish-matrix': ('ab_thumbnail_and_title_test_tracker.py', '--self-test'), 'offline-billboard-ooh-elevator-lcd-studio': ('elevator_frame_lcd_6s_punch_composer.py', '--self-test'), 'openai-docx': ('agency_acceptance_and_handover_minutes_docx.py', '--self-test'), 'openai-excel-live': ('excel_live_campaign_pivot_and_sync_planner.py', '--self-test'), 'openai-pdf': ('brand_compliance_certificate_pdf_builder.py', '--self-test'), 'openai-pptx': ('brand_kit_onboarding_master_deck_pptx.py', '--self-test'), 'openai-template-creator': ('brand_template_kit_packager.py', '--self-test'), 'openai-xlsx': ('content_production_tracker_gantt_xlsx.py', '--self-test'), 'pediatric-family-nutrition-compliance-guard': ('age_restriction_and_parent_trust_linter.py', '--self-test'), 'personal-brand-founder-ceo-architect': ('founder_authority_30day_pillar_matrix.py', '--self-test'), 'pet-care-vet-clinic-and-nutrition-reels': ('pet_coat_digestive_care_and_vet_visit_stage.py', '--self-test'), 'pharma-clinic-comment-seeding-and-faq': ('compliant_faq_and_objection_script_bank.py', '--self-test'), 'pharmaceutical-ad-compliance-vn': ('clinic_medical_service_ad_linter_vn.py', '--self-test'), 'pharmacy-counter-otc-posm-display-studio': ('pharmacist_counter_dialog_and_posm_wobbler_svg.py', '--self-test'), 'phim-ai-flow-prompt': ('facial_micro_expression_and_gesture_lexicon.py', '--self-test'), 'photoshop-pro-studio': ('birefnet_batch_cutout_and_scale_normalizer.py', '--self-test'), 'podcast-doanh-nhan-bds': ('jcut_lcut_multicam_switcher.py', '--self-test'), 'podcast-guest-remote-riverside-fixer': ('dual_mic_loudness_match_and_crosstalk_ducking_ffscript.py', '--self-test'), 'premiere-aftereffects-dynamic-link-hub': ('adobe_2027_roundtrip_orchestrator.py', '--self-test'), 'premiere-pro-master-editor': ('premiere_batch_export_preset_and_qc_validator.py', '--self-test'), 'ps': ('ps_4layer_commercial_poster_validator.py', '--self-test'), 'real-estate-3d-drone-callout-studio': ('amenity_radius_1km_3km_5km_rings_svg.py', '--self-test'), 'recruitment-employer-branding-culture-reels': ('day_in_the_life_pharmacist_clinic_storyboard.py', '--self-test'), 'remotion-best-practices': ('remotion_codebase_static_linter.py', '--self-test'), 'remotion-captions': ('face_safe_box_safe_word_highlighter.py', '--self-test'), 'remotion-create': ('remotion_monorepo_multi_brand_template_builder.py', '--self-test'), 'remotion-docs': ('offline_remotion_api_cheatsheet.py', '--self-test'), 'remotion-interactivity': ('interactive_player_hotspot_builder.py', '--self-test'), 'remotion-license': ('license_compliance_checker.py', '--self-test'), 'remotion-maps': ('clinic_showroom_route_locator_builder.py', '--self-test'), 'remotion-markup': ('overlay_physics_tsx_presets.py', '--self-test'), 'remotion-multimedia': ('mediabunny_av_probe_and_sync.py', '--self-test'), 'remotion-render': ('nvenc_remotion_render_guard.py', '--self-test'), 'remotion-saas': ('cloud_render_job_queue.py', '--self-test'), 'remotion-studio': ('remotion_preview_diagnostics.py', '--self-test'), 'remotion-to-hyperframes': ('spring_and_interpolate_fidelity_tester.py', '--self-test'), 'remotion-upgrade': ('remotion_breaking_change_codemod_scanner.py', '--self-test'), 'reverse-any-video': ('audio_beat_and_cut_rhythm_extractor.py', '--self-test'), 'salon-fnb-bds-brand-factory': ('customer_testimonial_quote_card_and_star_stage.py', '--self-test'), 'senior-memory-brain-circulation-director': ('cognitive_focus_ginkgo_routine_and_large_type_stage.py', '--self-test'), 'shopee-lazada-ecommerce-video-studio': ('mega_campaign_double_day_batch_matrix.py', '--self-test'), 'short-drama-cliffhanger-series-planner': ('five_episode_arc_and_ep_end_open_loop_scorer.py', '--self-test'), 'sleep-stress-neuro-relaxation-wellness': ('circadian_sleep_wave_and_herbal_calm_stage.py', '--self-test'), 'slideshow': ('agency_pitch_deck_builder.py', '--self-test'), 'sora-veo-cinematic-director': ('broll_product_macro_director.py', '--self-test'), 'spa-aesthetic-skin-clinic-tvc-director': ('skin_consultation_4step_experience_reel.py', '--self-test'), 'studio-centennial-100skills-health-doctor': ('centennial_skill_ecosystem_doctor.py', '--self-test'), 'studio-cross-machine-drive-sync-verifier': ('home_pc_one_click_pull_from_drive_script_gen.py', '--self-test'), 'studio-disaster-recovery-and-project-archiver': ('cold_storage_drive_dedup_and_restore_manifest.py', '--self-test'), 'studio-hardware-ssd-nvenc-profiler': ('rtx4070_ssd_io_and_ffmpeg_benchmark_guard.py', '--self-test'), 'studio-master-end-to-end-autopilot': ('daily_batch_queue_and_gpu_slot_scheduler.py', '--self-test'), 'studio-multi-brand-voice-and-bgm-mastering-hub': ('broadcast_lufs_truepeak_and_voice_pocket_master.py', '--self-test'), 'studio-prompt-benchmark-and-regression-suite': ('cross_skill_guardrail_chaos_fuzzer.py', '--self-test'), 'studio-universal-cli-cookbook-generator': ('brand_workflow_cheatsheet_generator.py', '--self-test'), 'style-sampling': ('collage_paper_cutout_and_halftone_svg_stage.py', '--self-test'), 'tactile-sfx-foley-architect': ('foley_cue_sheet_and_pitch_stepper.py', '--self-test'), 'talking-head-ngoi-ban': ('behind_shoulder_card_generator.py', '--self-test'), 'talking-head-v3': ('behind_head_halo_ring_and_keyword_stage.py', '--self-test'), 'tiktok-reels-shorts-algorithm-hook': ('comment_trigger_open_question_architect.py', '--self-test'), 'tiktok-shop-gmvmx-conversion-engine': ('affiliate_creator_sample_brief_and_spark_pack.py', '--self-test'), 'tlh-3000-media-vault-curator': ('media_vault_smart_bgm_sfx_selector.py', '--self-test'), 'tvc-khong-gian-dich-vu': ('capcut_roundtrip_crop_and_lut_verifier.py', '--self-test'), 'tvc-qc-san-pham': ('packshot_reflection_and_pedestal_svg_stage.py', '--self-test'), 'ugc-testimonial-customer-story-director': ('authentic_customer_review_interview_and_quote_stage.py', '--self-test'), 'video-qc-auditor': ('audio_phase_clipping_and_silence_auditor.py', '--self-test'), 'viet-han-video-ban-hang': ('clinic_doctor_credential_lowerthird_builder.py', '--self-test'), 'vietnam-hospitality-resort-hotel-tvc': ('golden_hour_villa_tour_and_booking_offer_card.py', '--self-test'), 'vietnam-seasonal-mega-campaign-engine': ('corporate_b2b_gift_hamper_proposal_builder.py', '--self-test'), 'vietnam-traditional-herbal-storytelling': ('dong_y_herbal_origin_and_gmp_bridge_builder.py', '--self-test'), 'vietnamese-3d-gradient-typography': ('brand_headline_pair_contrast_auditor.py', '--self-test'), 'viral-3hook-script-architect': ('competitor_ad_hook_deconstructor.py', '--self-test'), 'voice-studio-omnivoice-master': ('dialogue_two_speaker_turn_timing_mixer.py', '--self-test'), 'wedding-bridal-jewelry-luxury-film-director': ('bridal_fitting_timeline_and_wedding_day_shotlist.py', '--self-test'), 'youtube-community-zalo-oa-broadcast-repurposer': ('video_to_carousel_infographic_and_zalo_oa_article.py', '--self-test'), 'youtube-longform-16x9-architect': ('compilation_3episodes_seamless_stitcher.py', '--self-test'), 'youtube-shorts-green-screen-news-commentary': ('greenscreen_article_citation_stage_builder.py', '--self-test'), 'zalo-fb-readonly-intel': ('daily_promo_and_testimonial_extractor.py', '--self-test'), 'zalo-strict-whitelist-guard': ('ct_hang_daily_report_composer_and_gate.py', '--self-test')}
for _slug, _entry in _V28_AUTO_ENTRIES.items():
    PYTHON_ENTRY_POINTS.setdefault(_slug, _entry)
_EXISTING_ROUTED = {s for r in ROUTES for s in r.skills}
_V28_EXTRA_ROUTES = tuple(
    Route(140, (_slug, 'studio-master-end-to-end-autopilot', 'video-qc-auditor'), _kw)
    for _slug, _kw in [('after-effects-2027-jsx-studio', ('after-effects-2027-jsx-studio', 'after effects 2027 jsx studio')), ('agency-ad-account-appeal-and-policy-shield', ('agency-ad-account-appeal-and-policy-shield', 'agency ad account appeal and policy shield')), ('agency-client-deliverables', ('agency-client-deliverables', 'agency client deliverables')), ('ai-video-account-rotator', ('ai-video-account-rotator', 'ai video account rotator')), ('an-vuong-daily-autopilot', ('an-vuong-daily-autopilot', 'an vuong daily autopilot')), ('automotive-showroom-delivery-film-director', ('automotive-showroom-delivery-film-director', 'automotive showroom delivery film director')), ('b2b-corporate-profile-and-factory-pitch-film', ('b2b-corporate-profile-and-factory-pitch-film', 'b2b corporate profile and factory pitch film')), ('b2b-distributor-dealer-recruitment-video', ('b2b-distributor-dealer-recruitment-video', 'b2b distributor dealer recruitment video')), ('beauty-salon-hair-color-balayage-tvc', ('beauty-salon-hair-color-balayage-tvc', 'beauty salon hair color balayage tvc')), ('before-after-compliant-transformation-studio', ('before-after-compliant-transformation-studio', 'before after compliant transformation studio')), ('bone-joint-calcium-senior-care-director', ('bone-joint-calcium-senior-care-director', 'bone joint calcium senior care director')), ('brand-documentary-anniversary-film-director', ('brand-documentary-anniversary-film-director', 'brand documentary anniversary film director')), ('brand-kit-cutout-vault', ('brand-kit-cutout-vault', 'brand kit cutout vault')), ('canva-brand-autofill-bridge', ('canva-brand-autofill-bridge', 'canva brand autofill bridge')), ('capcut-pro-editor', ('capcut-pro-editor', 'capcut pro editor')), ('cardiovascular-blood-flow-omega3-coq10-director', ('cardiovascular-blood-flow-omega3-coq10-director', 'cardiovascular blood flow omega3 coq10 director')), ('client-feedback-timecode-revision-engine', ('client-feedback-timecode-revision-engine', 'client feedback timecode revision engine')), ('coffee-tea-bakery-artisan-beverage-reels', ('coffee-tea-bakery-artisan-beverage-reels', 'coffee tea bakery artisan beverage reels')), ('crisis-pr-brand-trust-shield-director', ('crisis-pr-brand-trust-shield-director', 'crisis pr brand trust shield director')), ('customer-retention-crm-video-gift-card', ('customer-retention-crm-video-gift-card', 'customer retention crm video gift card')), ('customer-unboxing-asmr-sensory-director', ('customer-unboxing-asmr-sensory-director', 'customer unboxing asmr sensory director')), ('dao-ly-storytelling-vf', ('dao-ly-storytelling-vf', 'dao ly storytelling vf')), ('dental-orthodontic-smile-journey-studio', ('dental-orthodontic-smile-journey-studio', 'dental orthodontic smile journey studio')), ('derma-cosmetic-cellular-3d-visualizer', ('derma-cosmetic-cellular-3d-visualizer', 'derma cosmetic cellular 3d visualizer')), ('digestive-stomach-reflux-visual-director', ('digestive-stomach-reflux-visual-director', 'digestive stomach reflux visual director')), ('ecommerce-product-360-spin-and-zoom-card', ('ecommerce-product-360-spin-and-zoom-card', 'ecommerce product 360 spin and zoom card')), ('event-gala-award-led-backdrop-architect', ('event-gala-award-led-backdrop-architect', 'event gala award led backdrop architect')), ('eye-vision-blue-light-lutein-care-director', ('eye-vision-blue-light-lutein-care-director', 'eye vision blue light lutein care director')), ('facebook-reels-andromeda-ads-architect', ('facebook-reels-andromeda-ads-architect', 'facebook reels andromeda ads architect')), ('fashion-lookbook-editorial-reels-studio', ('fashion-lookbook-editorial-reels-studio', 'fashion lookbook editorial reels studio')), ('figma', ('figma', 'figma')), ('fitness-gym-protein-nutrition-reels', ('fitness-gym-protein-nutrition-reels', 'fitness gym protein nutrition reels')), ('flash-sale-livestream-countdown-promo-engine', ('flash-sale-livestream-countdown-promo-engine', 'flash sale livestream countdown promo engine')), ('fnb-culinary-macro-tvc-director', ('fnb-culinary-macro-tvc-director', 'fnb culinary macro tvc director')), ('franchise-chain-store-grand-opening-director', ('franchise-chain-store-grand-opening-director', 'franchise chain store grand opening director')), ('google-drive-two-way-sync', ('google-drive-two-way-sync', 'google drive two way sync')), ('hair-loss-scalp-follicle-recovery-studio', ('hair-loss-scalp-follicle-recovery-studio', 'hair loss scalp follicle recovery studio')), ('htpm-k6-master-producer', ('htpm-k6-master-producer', 'htpm k6 master producer')), ('hyperframes', ('hyperframes', 'hyperframes')), ('hyperframes-cli', ('hyperframes-cli', 'hyperframes cli')), ('hyperframes-registry', ('hyperframes-registry', 'hyperframes registry')), ('immune-respiratory-throat-seasonal-shield', ('immune-respiratory-throat-seasonal-shield', 'immune respiratory throat seasonal shield')), ('infinite-canvas-parallel-studio', ('infinite-canvas-parallel-studio', 'infinite canvas parallel studio')), ('k4-chuyen-trong-nha-director', ('k4-chuyen-trong-nha-director', 'k4 chuyen trong nha director')), ('kids-education-english-center-enrollment-reels', ('kids-education-english-center-enrollment-reels', 'kids education english center enrollment reels')), ('kobe-motion-talking-head', ('kobe-motion-talking-head', 'kobe motion talking head')), ('koc-kol-booking-and-review-director', ('koc-kol-booking-and-review-director', 'koc kol booking and review director')), ('liver-detox-cooling-herbal-tea-director', ('liver-detox-cooling-herbal-tea-director', 'liver detox cooling herbal tea director')), ('livestream-highlight-reels-clipper', ('livestream-highlight-reels-clipper', 'livestream highlight reels clipper')), ('lut-color-grading-harmonizer', ('lut-color-grading-harmonizer', 'lut color grading harmonizer')), ('luxury-interior-architecture-film-studio', ('luxury-interior-architecture-film-studio', 'luxury interior architecture film studio')), ('maternal-postpartum-wellness-content-guard', ('maternal-postpartum-wellness-content-guard', 'maternal postpartum wellness content guard')), ('media-use', ('media-use', 'media use')), ('medical-clinic-patient-journey-director', ('medical-clinic-patient-journey-director', 'medical clinic patient journey director')), ('men-vitality-urology-discreet-marketing', ('men-vitality-urology-discreet-marketing', 'men vitality urology discreet marketing')), ('metabolic-blood-sugar-weight-balance-director', ('metabolic-blood-sugar-weight-balance-director', 'metabolic blood sugar weight balance director')), ('mini-course-edtech-microlearning-studio', ('mini-course-edtech-microlearning-studio', 'mini course edtech microlearning studio')), ('multi-platform-publish-matrix', ('multi-platform-publish-matrix', 'multi platform publish matrix')), ('offline-billboard-ooh-elevator-lcd-studio', ('offline-billboard-ooh-elevator-lcd-studio', 'offline billboard ooh elevator lcd studio')), ('openai-docx', ('openai-docx', 'openai docx')), ('openai-excel-live', ('openai-excel-live', 'openai excel live')), ('openai-pdf', ('openai-pdf', 'openai pdf')), ('openai-pptx', ('openai-pptx', 'openai pptx')), ('openai-template-creator', ('openai-template-creator', 'openai template creator')), ('openai-xlsx', ('openai-xlsx', 'openai xlsx')), ('pediatric-family-nutrition-compliance-guard', ('pediatric-family-nutrition-compliance-guard', 'pediatric family nutrition compliance guard')), ('personal-brand-founder-ceo-architect', ('personal-brand-founder-ceo-architect', 'personal brand founder ceo architect')), ('pet-care-vet-clinic-and-nutrition-reels', ('pet-care-vet-clinic-and-nutrition-reels', 'pet care vet clinic and nutrition reels')), ('pharma-clinic-comment-seeding-and-faq', ('pharma-clinic-comment-seeding-and-faq', 'pharma clinic comment seeding and faq')), ('pharmaceutical-ad-compliance-vn', ('pharmaceutical-ad-compliance-vn', 'pharmaceutical ad compliance vn')), ('pharmacy-counter-otc-posm-display-studio', ('pharmacy-counter-otc-posm-display-studio', 'pharmacy counter otc posm display studio')), ('phim-ai-flow-prompt', ('phim-ai-flow-prompt', 'phim ai flow prompt')), ('photoshop-pro-studio', ('photoshop-pro-studio', 'photoshop pro studio')), ('podcast-doanh-nhan-bds', ('podcast-doanh-nhan-bds', 'podcast doanh nhan bds')), ('podcast-guest-remote-riverside-fixer', ('podcast-guest-remote-riverside-fixer', 'podcast guest remote riverside fixer')), ('premiere-aftereffects-dynamic-link-hub', ('premiere-aftereffects-dynamic-link-hub', 'premiere aftereffects dynamic link hub')), ('premiere-pro-master-editor', ('premiere-pro-master-editor', 'premiere pro master editor')), ('ps', ('ps', 'ps')), ('real-estate-3d-drone-callout-studio', ('real-estate-3d-drone-callout-studio', 'real estate 3d drone callout studio')), ('recruitment-employer-branding-culture-reels', ('recruitment-employer-branding-culture-reels', 'recruitment employer branding culture reels')), ('remotion-best-practices', ('remotion-best-practices', 'remotion best practices')), ('remotion-captions', ('remotion-captions', 'remotion captions')), ('remotion-create', ('remotion-create', 'remotion create')), ('remotion-docs', ('remotion-docs', 'remotion docs')), ('remotion-interactivity', ('remotion-interactivity', 'remotion interactivity')), ('remotion-license', ('remotion-license', 'remotion license')), ('remotion-maps', ('remotion-maps', 'remotion maps')), ('remotion-markup', ('remotion-markup', 'remotion markup')), ('remotion-multimedia', ('remotion-multimedia', 'remotion multimedia')), ('remotion-render', ('remotion-render', 'remotion render')), ('remotion-saas', ('remotion-saas', 'remotion saas')), ('remotion-studio', ('remotion-studio', 'remotion studio')), ('remotion-to-hyperframes', ('remotion-to-hyperframes', 'remotion to hyperframes')), ('remotion-upgrade', ('remotion-upgrade', 'remotion upgrade')), ('reverse-any-video', ('reverse-any-video', 'reverse any video')), ('salon-fnb-bds-brand-factory', ('salon-fnb-bds-brand-factory', 'salon fnb bds brand factory')), ('senior-memory-brain-circulation-director', ('senior-memory-brain-circulation-director', 'senior memory brain circulation director')), ('shopee-lazada-ecommerce-video-studio', ('shopee-lazada-ecommerce-video-studio', 'shopee lazada ecommerce video studio')), ('short-drama-cliffhanger-series-planner', ('short-drama-cliffhanger-series-planner', 'short drama cliffhanger series planner')), ('sleep-stress-neuro-relaxation-wellness', ('sleep-stress-neuro-relaxation-wellness', 'sleep stress neuro relaxation wellness')), ('slideshow', ('slideshow', 'slideshow')), ('sora-veo-cinematic-director', ('sora-veo-cinematic-director', 'sora veo cinematic director')), ('spa-aesthetic-skin-clinic-tvc-director', ('spa-aesthetic-skin-clinic-tvc-director', 'spa aesthetic skin clinic tvc director')), ('studio-centennial-100skills-health-doctor', ('studio-centennial-100skills-health-doctor', 'studio centennial 100skills health doctor')), ('studio-cross-machine-drive-sync-verifier', ('studio-cross-machine-drive-sync-verifier', 'studio cross machine drive sync verifier')), ('studio-disaster-recovery-and-project-archiver', ('studio-disaster-recovery-and-project-archiver', 'studio disaster recovery and project archiver')), ('studio-hardware-ssd-nvenc-profiler', ('studio-hardware-ssd-nvenc-profiler', 'studio hardware ssd nvenc profiler')), ('studio-master-end-to-end-autopilot', ('studio-master-end-to-end-autopilot', 'studio master end to end autopilot')), ('studio-multi-brand-voice-and-bgm-mastering-hub', ('studio-multi-brand-voice-and-bgm-mastering-hub', 'studio multi brand voice and bgm mastering hub')), ('studio-prompt-benchmark-and-regression-suite', ('studio-prompt-benchmark-and-regression-suite', 'studio prompt benchmark and regression suite')), ('studio-universal-cli-cookbook-generator', ('studio-universal-cli-cookbook-generator', 'studio universal cli cookbook generator')), ('style-sampling', ('style-sampling', 'style sampling')), ('tactile-sfx-foley-architect', ('tactile-sfx-foley-architect', 'tactile sfx foley architect')), ('talking-head-ngoi-ban', ('talking-head-ngoi-ban', 'talking head ngoi ban')), ('talking-head-v3', ('talking-head-v3', 'talking head v3')), ('tiktok-reels-shorts-algorithm-hook', ('tiktok-reels-shorts-algorithm-hook', 'tiktok reels shorts algorithm hook')), ('tiktok-shop-gmvmx-conversion-engine', ('tiktok-shop-gmvmx-conversion-engine', 'tiktok shop gmvmx conversion engine')), ('tlh-3000-media-vault-curator', ('tlh-3000-media-vault-curator', 'tlh 3000 media vault curator')), ('tvc-khong-gian-dich-vu', ('tvc-khong-gian-dich-vu', 'tvc khong gian dich vu')), ('tvc-qc-san-pham', ('tvc-qc-san-pham', 'tvc qc san pham')), ('ugc-testimonial-customer-story-director', ('ugc-testimonial-customer-story-director', 'ugc testimonial customer story director')), ('video-qc-auditor', ('video-qc-auditor', 'video qc auditor')), ('viet-han-video-ban-hang', ('viet-han-video-ban-hang', 'viet han video ban hang')), ('vietnam-hospitality-resort-hotel-tvc', ('vietnam-hospitality-resort-hotel-tvc', 'vietnam hospitality resort hotel tvc')), ('vietnam-seasonal-mega-campaign-engine', ('vietnam-seasonal-mega-campaign-engine', 'vietnam seasonal mega campaign engine')), ('vietnam-traditional-herbal-storytelling', ('vietnam-traditional-herbal-storytelling', 'vietnam traditional herbal storytelling')), ('vietnamese-3d-gradient-typography', ('vietnamese-3d-gradient-typography', 'vietnamese 3d gradient typography')), ('viral-3hook-script-architect', ('viral-3hook-script-architect', 'viral 3hook script architect')), ('voice-studio-omnivoice-master', ('voice-studio-omnivoice-master', 'voice studio omnivoice master')), ('wedding-bridal-jewelry-luxury-film-director', ('wedding-bridal-jewelry-luxury-film-director', 'wedding bridal jewelry luxury film director')), ('youtube-community-zalo-oa-broadcast-repurposer', ('youtube-community-zalo-oa-broadcast-repurposer', 'youtube community zalo oa broadcast repurposer')), ('youtube-longform-16x9-architect', ('youtube-longform-16x9-architect', 'youtube longform 16x9 architect')), ('youtube-shorts-green-screen-news-commentary', ('youtube-shorts-green-screen-news-commentary', 'youtube shorts green screen news commentary')), ('zalo-fb-readonly-intel', ('zalo-fb-readonly-intel', 'zalo fb readonly intel')), ('zalo-strict-whitelist-guard', ('zalo-strict-whitelist-guard', 'zalo strict whitelist guard'))]
    if _slug not in _EXISTING_ROUTED
)
ROUTES = (*ROUTES, *_V28_EXTRA_ROUTES)


def find_skills_root() -> Path:
    here = Path(__file__).resolve().parent
    for directory in (here, *here.parents):
        if directory.name == SKILL_STORE.name and directory.parent.name == SKILL_STORE.parent.name:
            return directory
        candidate = directory / SKILL_STORE
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError(f"Không tìm thấy {SKILL_STORE.as_posix()} từ {here}")


def _parse_frontmatter_fallback(block: str) -> dict[str, str]:
    result: dict[str, str] = {}
    current_key: str | None = None
    buffer: list[str] = []
    for raw in block.splitlines():
        match = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", raw)
        if match and not raw.startswith((" ", "\t")):
            if current_key is not None:
                result[current_key] = " ".join(buffer).strip()
            current_key = match.group(1)
            val = match.group(2).strip()
            if val in {">-", "|", ">", "|-"}:
                buffer = []
            else:
                buffer = [val.strip("'\"")]
        elif current_key is not None:
            buffer.append(raw.strip())
    if current_key is not None:
        result[current_key] = " ".join(buffer).strip()
    return result


def read_frontmatter(guide: Path, yaml_mod=None) -> tuple[str, str]:
    lines = guide.read_text(encoding="utf-8-sig").splitlines()
    if lines and lines[0].strip() == "---":
        for index, line in enumerate(lines[1:], start=1):
            if line.rstrip() in {"---", "..."}:
                block = "\n".join(lines[1:index])
                if yaml_mod is not None:
                    try:
                        data = yaml_mod.safe_load(block)
                    except yaml_mod.YAMLError as exc:
                        raise ValueError(f"YAML lỗi trong {guide}: {exc}") from exc
                else:
                    data = _parse_frontmatter_fallback(block)
                if isinstance(data, dict) and all(
                    isinstance(data.get(key), str) and data[key].strip()
                    for key in ("name", "description")
                ):
                    return data["name"].strip(), " ".join(data["description"].split())
                break
    raise ValueError(f"Frontmatter cần có name và description trong {guide}")


def list_tools(skill_dir: Path, subdir: str) -> tuple[str, ...]:
    target = skill_dir / subdir
    if not target.is_dir():
        return ()
    tools = []
    for path in target.rglob("*"):
        relative = path.relative_to(skill_dir)
        if path.is_file() and not any(
            part.startswith(".") or part in IGNORED_DIR_PARTS for part in relative.parts
        ):
            tools.append(relative.as_posix())
    return tuple(sorted(tools, key=str.casefold))


def discover_skills(root: Path) -> dict[str, Skill]:
    try:
        import yaml as yaml_mod
    except ImportError:
        yaml_mod = None

    skills: dict[str, Skill] = {}
    for guide in sorted(root.glob("*/SKILL.md")):
        name, description = read_frontmatter(guide, yaml_mod)
        skill = Skill(
            guide=guide,
            name=name,
            description=description,
            scripts=list_tools(guide.parent, "scripts"),
            templates=list_tools(guide.parent, "templates"),
        )
        skills[skill.slug] = skill
    if not skills:
        raise ValueError(f"Kho không có tệp SKILL.md: {root}")
    return skills


def normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold()).replace("đ", "d")
    accent_free = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.findall(r"[^\W_]+", accent_free))


def recommend(skills: dict[str, Skill], request: str) -> list[tuple[Skill, tuple[str, ...]]]:
    normalized = normalize(request)
    search_text = f" {normalized} "
    # QC trong tên TVC QC sản phẩm là viết tắt của quảng cáo.
    qc_text = search_text.replace(" tvc qc san pham ", " tvc san pham ")
    matches: dict[str, dict[str, int]] = {}

    for route in ROUTES:
        keyword = max(
            (
                term
                for term in route.keywords
                if f" {normalize(term)} " in (qc_text if term == "qc" else search_text)
            ),
            key=len,
            default=None,
        )
        if keyword is None:
            continue
        for slug, points in zip(route.skills, (route.priority, 62, 48)):
            if slug in skills:
                evidence = matches.setdefault(slug, {})
                evidence[keyword] = max(points, evidence.get(keyword, 0))

    for skill in skills.values():
        names = {normalize(skill.slug), normalize(skill.name)}
        explicit_id = re.search(rf"(?<![\w-]){re.escape(skill.slug)}(?![\w-])", request, re.IGNORECASE)
        if normalized in names or ("-" in skill.slug and explicit_id):
            matches.setdefault(skill.slug, {})[skill.slug] = 200

    def rank(slug: str) -> tuple[int, int, str]:
        scores = matches[slug].values()
        return -max(scores), -sum(scores), slug

    return [
        (skills[slug], tuple(sorted(matches[slug], key=matches[slug].get, reverse=True)))
        for slug in sorted(matches, key=rank)[:3]
    ]


def powershell_literal(value: str | Path) -> str:
    return "'" + re.sub(r"['\u2018\u2019]", lambda match: match[0] * 2, str(value)) + "'"


def _format_python_command(skill: Skill, entry: tuple[str, ...]) -> tuple[str, str]:
    script = skill.guide.parent / "scripts" / entry[0]
    args = " ".join(arg if arg.startswith("--") else powershell_literal(arg) for arg in entry[1:])
    label = {"--self-test": "Tự kiểm tra", "--help": "Xem cách dùng CLI"}.get(entry[1], "Chạy mẫu")
    return label, f"& {powershell_literal(sys.executable)} -X utf8 {powershell_literal(script)} {args}"


def command_for(skill: Skill, evidence: tuple[str, ...]) -> tuple[str, str]:
    jsx = "scripts/ae2027_luxury_tvc_builder.jsx"
    if (
        skill.slug == "tvc-qc-san-pham"
        and jsx in skill.scripts
        and any(keyword in AFTER_EFFECTS_KEYWORDS for keyword in evidence)
        and AFTER_EFFECTS.is_file()
    ):
        return (
            "Dựng composition trong project After Effects đang mở",
            f"& {powershell_literal(AFTER_EFFECTS)} -r {powershell_literal(skill.guide.parent / jsx)}",
        )

    evidence_norm = {normalize(item) for item in evidence}
    for ctx_slug, ctx_terms, ctx_entry in CONTEXT_ENTRY_POINTS:
        if (
            ctx_slug == skill.slug
            and f"scripts/{ctx_entry[0]}" in skill.scripts
            and any(normalize(term) in evidence_norm for term in ctx_terms)
        ):
            return _format_python_command(skill, ctx_entry)

    entry = PYTHON_ENTRY_POINTS.get(skill.slug)
    if entry and f"scripts/{entry[0]}" in skill.scripts:
        return _format_python_command(skill, entry)

    mjs = "scripts/create-template-skill.mjs"
    if skill.slug == "openai-template-creator" and mjs in skill.scripts:
        return (
            "Mở hướng dẫn tạo template skill (Node .mjs)",
            f"Get-Content -LiteralPath {powershell_literal(skill.guide)} -Encoding UTF8",
        )

    return "Mở hướng dẫn quy trình", f"Get-Content -LiteralPath {powershell_literal(skill.guide)} -Encoding UTF8"


def print_inventory(root: Path, skills: dict[str, Skill]) -> None:
    print(f"Kho Full Studio V34 Codex Sovereign · {len(skills)} kỹ năng · {root}")
    for skill in skills.values():
        label = skill.slug if skill.name == skill.slug else f"{skill.slug}  [{skill.name}]"
        print(f"\n{label}\n  {skill.description}")
        for folder, files in (("scripts", skill.scripts), ("templates", skill.templates)):
            print(f"  {folder}/ ({len(files)})")
            for file in files:
                print(f"    {file}")


def _discover_self_test_scripts(root: Path) -> list[Path]:
    found: dict[Path, Path] = {}
    for rel in (*REQUIRED_V7_SCRIPTS, *REQUIRED_V8_SCRIPTS, *REQUIRED_V85_SCRIPTS):
        candidate = root / rel
        found[candidate.resolve()] = candidate

    for path in sorted(root.rglob("*.py")):
        if any(part in IGNORED_DIR_PARTS for part in path.parts):
            continue
        if path.name == Path(__file__).name:
            continue
        try:
            text = path.read_text(encoding="utf-8-sig", errors="ignore")
        except OSError:
            continue
        if "--self-test" in text:
            found.setdefault(path.resolve(), path)

    return sorted(found.values(), key=lambda p: p.relative_to(root).as_posix().casefold())


def self_test(root: Path) -> int:
    t_start = time.perf_counter()
    failures = 0

    # 1. Kiểm tra phát hiện đủ 51/51 kỹ năng & hợp lệ YAML frontmatter
    try:
        skills = discover_skills(root)
    except ValueError as exc:
        print(f"[FAIL] discover_skills: {exc}", file=sys.stderr)
        return 1

    skill_count_ok = len(skills) >= EXPECTED_MIN_SKILLS
    print(f"skills_discovered: {len(skills)} kỹ năng (yêu cầu >= {EXPECTED_MIN_SKILLS}) · {root}")
    if not skill_count_ok:
        failures += 1
        print(f"[FAIL] Thiếu kỹ năng: tìm thấy {len(skills)} < {EXPECTED_MIN_SKILLS}", file=sys.stderr)

    # Kiểm tra mọi slug trong ROUTES, PYTHON_ENTRY_POINTS và CONTEXT_ENTRY_POINTS đều hợp lệ,
    # đồng thời 100% kỹ năng có scripts/*.py đều có entry point và 51/51 kỹ năng đều định tuyến được.
    missing_route_slugs = sorted(
        {slug for route in ROUTES for slug in route.skills if slug not in skills}
    )
    missing_entry_slugs = sorted(slug for slug in PYTHON_ENTRY_POINTS if slug not in skills)
    broken_entry_scripts = sorted(
        f"{slug}:{entry[0]}"
        for slug, entry in PYTHON_ENTRY_POINTS.items()
        if slug in skills and f"scripts/{entry[0]}" not in skills[slug].scripts
    )
    broken_ctx_scripts = sorted(
        f"{slug}:{entry[0]}"
        for slug, _, entry in CONTEXT_ENTRY_POINTS
        if slug not in skills or f"scripts/{entry[0]}" not in skills[slug].scripts
    )
    missing_python_skill_entries = sorted(
        slug
        for slug, skill in skills.items()
        if any(rel.endswith(".py") and rel.count("/") == 1 for rel in skill.scripts)
        and slug not in PYTHON_ENTRY_POINTS
    )
    routed_slugs = {slug for route in ROUTES for slug in route.skills}
    unrouted_skills = sorted(slug for slug in skills if slug not in routed_slugs)
    if (
        missing_route_slugs
        or missing_entry_slugs
        or broken_entry_scripts
        or broken_ctx_scripts
        or missing_python_skill_entries
        or unrouted_skills
    ):
        failures += 1
        print(
            f"[FAIL] Định tuyến lệch: missing_route={missing_route_slugs}, "
            f"missing_entry={missing_entry_slugs}, broken_entry={broken_entry_scripts}, "
            f"broken_ctx={broken_ctx_scripts}, missing_py_entries={missing_python_skill_entries}, "
            f"unrouted={unrouted_skills}",
            file=sys.stderr,
        )
    else:
        print(
            f"routing_coverage: {len(routed_slugs)}/{len(skills)} kỹ năng có Route riêng ({len(ROUTES)} luật) · "
            f"{len(PYTHON_ENTRY_POINTS)}/{len(PYTHON_ENTRY_POINTS)} entry Python hợp lệ"
        )

    # 2. Kiểm tra py_compile 100% file .py trong kho
    sources = sorted(
        path
        for path in root.rglob("*.py")
        if path.is_file() and not any(part in IGNORED_DIR_PARTS for part in path.parts)
    )
    if not sources:
        print(f"[FAIL] Không tìm thấy tệp Python trong {root}", file=sys.stderr)
        return 1

    compile_failures = 0
    with tempfile.TemporaryDirectory(prefix="studio-skill-router-") as temporary:
        bytecode = str(Path(temporary) / "check.pyc")
        for source in sources:
            try:
                py_compile.compile(str(source), cfile=bytecode, doraise=True)
            except (OSError, py_compile.PyCompileError) as exc:
                compile_failures += 1
                print(f"[FAIL] py_compile {source.relative_to(root)}: {exc}", file=sys.stderr)

    failures += compile_failures
    print(f"py_compile: {len(sources) - compile_failures}/{len(sources)} tệp Python đạt · {root}")

    # 3. Kiểm tra 17/17 script V7, 10/10 script V8 và 6/6 script V8.5 bắt buộc tồn tại
    for label, required in (
        ("v7_required_scripts", REQUIRED_V7_SCRIPTS),
        ("v8_required_scripts", REQUIRED_V8_SCRIPTS),
        ("v85_required_scripts", REQUIRED_V85_SCRIPTS),
    ):
        missing = [rel for rel in required if not (root / rel).is_file()]
        if missing:
            failures += len(missing)
            for rel in missing:
                print(f"[FAIL] Thiếu {label}: {rel}", file=sys.stderr)
        print(f"{label}: {len(required) - len(missing)}/{len(required)} script tồn tại")

    # 4. Chạy --self-test hàng loạt trên toàn bộ script V6/V7/V8/V8.5 (45 script)
    test_scripts = _discover_self_test_scripts(root)
    script_passed = 0
    script_total = len(test_scripts)
    if script_total < EXPECTED_MIN_SELF_TEST_SCRIPTS:
        failures += 1
        print(
            f"[FAIL] Số script --self-test ít hơn kỳ vọng: {script_total} < {EXPECTED_MIN_SELF_TEST_SCRIPTS}",
            file=sys.stderr,
        )
    print(f"batch_self_test: bắt đầu chạy song song {script_total} script V6 -> V28 (12 luồng)...")

    def _run_one_self_test(script: Path) -> tuple[str, bool, float, str]:
        rel = script.relative_to(root).as_posix()
        if not script.is_file():
            return rel, False, 0.0, "không tồn tại"
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(script), "--self-test"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            dt = time.perf_counter() - t0
            combined = f"{proc.stdout}\n{proc.stderr}"
            if proc.returncode == 0 and "SELF_TEST_OK" in combined:
                return rel, True, dt, ""
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
            return rel, False, dt, f"rc={proc.returncode} · {' | '.join(tail)}"
        except Exception as exc:  # noqa: BLE001
            return rel, False, time.perf_counter() - t0, str(exc)

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        results_list = list(pool.map(_run_one_self_test, test_scripts))

    for rel, ok, dt, detail in results_list:
        if ok:
            script_passed += 1
            print(f"  [PASS] {rel} ({dt:.2f}s)")
        else:
            failures += 1
            print(f"  [FAIL] {rel} ({dt:.2f}s) · {detail}", file=sys.stderr)

    print(f"script_self_tests: {script_passed}/{script_total} script V6 -> V28 PASS")

    # 5. Kiểm tra định tuyến nhanh (--recommend smoke check) cho các luồng trọng yếu V7/V8/V8.5
    smoke_cases: tuple[tuple[str, str, str | None], ...] = (
        # V7 Core
        ("Ngồi bàn HTPM, dựng video tư vấn dọc", "talking-head-ngoi-ban", "ngoi_ban_v6_validator_and_planner.py"),
        ("HTPM K6 Ngọc Long Hoàn cutout SP", "htpm-k6-master-producer", "htpm_sku_and_delivery_guard.py"),
        ("Voice Studio OmniVoice THANH THANH TVC cắt lặp 24fps", "voice-studio-omnivoice-master", "vo_24fps_grid_and_de_repeat.py"),
        ("Dựng video Đạo lý chữa lành vf cỡ cảnh T Tr C", "dao-ly-storytelling-vf", "dao_ly_shot_cadence_planner.py"),
        ("Kiểm định xuất bản đa nền tảng TikTok Reels Shorts", "multi-platform-publish-matrix", "platform_delivery_validator.py"),
        ("Remotion safezone blur-focus 9:16", "remotion-best-practices", "remotion_safezone_scaffold.py"),
        ("Remotion captions phụ đề phát sáng giữ màu", "remotion-captions", "remotion_word_glow_builder.py"),
        ("Photoshop MCP recipe eye_socket_guard harmonize", "ps", "ps_mcp_recipe_generator.py"),
        ("Figma design tokens sang brandkit css", "figma", "figma_tokens_to_brandkit.py"),
        ("Tìm kho 448 hiệu ứng offline HyperFrames", "hyperframes-registry", "offline_pack_finder.py"),
        ("Xuất slide HTML pitch deck khách hàng", "slideshow", "agency_pitch_deck_builder.py"),
        ("Xuất bảng tính KPI ngân sách Ads ROAS tồn kho SKU", "openai-xlsx", "studio_kpi_financial_sheet.py"),
        ("Xuất biên bản nghiệm thu PDF từ qc_pass.json", "openai-pdf", "qc_certificate_pdf_exporter.py"),
        ("Soạn hợp đồng báo giá kịch bản 3 cột docx", "openai-docx", "client_contract_and_script_docx.py"),
        ("Tạo PowerPoint storyboard chiến dịch pptx", "openai-pptx", "campaign_storyboard_pptx_builder.py"),
        ("HyperFrames render preflight kiểm tra font", "hyperframes-cli", "hyperframes_render_preflight.py"),
        ("Chuyển file tsx Remotion sang HyperFrames HTML", "remotion-to-hyperframes", "tsx_to_hf_mapper.py"),
        ("Nhân bản DNA tập phim mới từ blueprint", "style-sampling", "episode_dna_cloner.py"),
        ("Kiểm duyệt forensic batch qc video", "video-qc-auditor", "forensic_qc_analyzer.py"),
        # V8 Core
        ("Salon Feel Chicken SKANEST MS BĐS", "salon-fnb-bds-brand-factory", "multi_industry_brand_composer.py"),
        ("Xoay vòng tài khoản Video AI Gemini Web Pro Flow", "ai-video-account-rotator", "multi_account_quota_scheduler.py"),
        ("Kiểm tra Zalo whitelist CT Hằng chống nhắn nhầm", "zalo-fb-readonly-intel", "readonly_knowledge_digest.py"),
        ("Remotion Render NVENC GPU h264_nvenc xuất ngang", "remotion-render", "nvenc_remotion_render_guard.py"),
        ("Remotion Maps bản đồ 3D Việt Nam flyover", "remotion-maps", "vietnam_3d_map_flyover_builder.py"),
        ("Remotion Markup vật lý lớp phủ Blur-Focus Drop-Bounce", "remotion-markup", "overlay_physics_tsx_presets.py"),
        ("Remotion Interactivity hotspot thẻ SKU khi dừng", "remotion-interactivity", "interactive_player_hotspot_builder.py"),
        ("TVC QC sản phẩm full episode generator Beat-Grid", "tvc-qc-san-pham", "tvc_full_episode_generator.py"),
        ("Ngồi bàn batch 14 reels 5 theme variants sau vai", "talking-head-ngoi-ban", "behind_shoulder_card_generator.py"),
        ("Cắt lưới 2x2 Photoshop và tạo Contact Sheet QA", "photoshop-pro-studio", "quad_splitter_and_contact_sheet.py"),
        # V8.5 Core
        ("Canva CSV Bulk Create", "canva-brand-autofill-bridge", "canva_csv_campaign_matrix.py"),
        ("CapCut->HyperFrames bridge", "capcut-pro-editor", "capcut_to_hyperframes_bridge.py"),
        ("K4 Cast Bible", "phim-ai-flow-prompt", "k4_character_cast_bible_guard.py"),
        ("TVC Showroom KOL", "tvc-khong-gian-dich-vu", "spatial_tvc_kol_lowerthird_builder.py"),
        ("Smart BGM -38dBFS", "media-use", "smart_bgm_and_subtitle_burn_v8.py"),
        ("Remotion Init", "remotion-create", "studio_remotion_project_init.py"),
        # V36-V37 Photoshop Supreme
        ("Chữ 3D vàng Photoshop ps_vietnamese_3d_gold_text_layer_jsx", "photoshop-pro-studio", "ps_vietnamese_3d_gold_text_layer_jsx.py"),
        ("Dodge and burn trắng răng tự nhiên Photoshop", "photoshop-pro-studio", "ps_editorial_dodge_burn_and_smile_jsx.py"),
        ("Mood lighting LUT Photoshop gobo window shadow", "photoshop-pro-studio", "ps_commercial_mood_lighting_lut_jsx.py"),
        ("In ấn standee bleed CMYK 300dpi Photoshop", "photoshop-pro-studio", "ps_4k_print_bleed_and_cmyk_preflight.py"),
        ("Camera Raw XMP batch preset Photoshop", "photoshop-pro-studio", "ps_camera_raw_batch_xmp_applicator_jsx.py"),
        ("HDR nội thất bất động sản Photoshop window pull", "photoshop-pro-studio", "ps_hdr_property_interior_merge_jsx.py"),
        ("Ảnh sàn Shopee TikTokShop infographic USP Photoshop", "ps", "ps_shopee_tiktokshop_listing_psd_builder.py"),
        ("Mockup Smart Object batch thay hàng loạt Photoshop", "ps", "ps_perspective_smart_object_mockup_injector.py"),
        ("UXP bridge recover modal photoshop_busy Neural Filter", "ps", "ps_uxp_live_workflow_and_recovery.py"),
        ("Thumbnail A/B 3-Hook Photoshop Pain Desire Contrarian", "ps", "ps_social_thumbnail_ab_variant_generator.py"),
        ("Tách nền chai thủy tinh defringe glass specular cutout", "brand-kit-cutout-vault", "ps_glass_gloss_and_edge_defringe_jsx.py"),
        ("Bóng tiếp đất ambient occlusion cutout floor contact shadow", "brand-kit-cutout-vault", "ps_natural_floor_contact_shadow_jsx.py"),
        # V38 Workshop & Event Photoshop
        ("Lọc ảnh workshop sự kiện contact sheet", "photoshop-pro-studio", "ps_workshop_event_cull_and_group_grade.py"),
        ("Chỉnh màu đèn hỗn hợp workshop khử ám tím LED", "photoshop-pro-studio", "ps_workshop_mixed_lighting_skin_fix_jsx.py"),
        ("Retouch ảnh tập thể workshop khử bóng trán flash", "photoshop-pro-studio", "ps_workshop_group_portrait_harmonizer_jsx.py"),
        ("Dọn vật thừa ảnh workshop MCP xuất 2048px web", "ps", "ps_event_distraction_cleanup_and_export_mcp.py"),
        ("Kiểm tra sẵn sàng chỉnh ảnh workshop preflight", "ps", "ps_live_test_workshop_readiness_preflight.py"),
        ("Ghép ảnh workshop với sản phẩm thật recap 9:16", "brand-kit-cutout-vault", "ps_workshop_stage_product_composite_jsx.py"),
        ("Bento album workshop collage Photoshop", "photoshop-pro-studio", "ps_workshop_bento_album_and_recap_collage_jsx.py"),
        ("Đồng bộ màu keyframe XMP workshop Photoshop", "photoshop-pro-studio", "ps_workshop_lightroom_xmp_sync_and_batch_runner.py"),
        ("Thẻ tên VIP diễn giả quote card workshop", "ps", "ps_workshop_vip_namecard_and_testimonial_jsx.py"),
        # V40 Codex + Antigravity Workshop Mastery
        ("Cân bằng da nhiều khuôn mặt workshop", "photoshop-pro-studio", "ps_workshop_auto_face_skin_zone_calibrator_jsx.py"),
        ("EXIF lens profile distortion CA workshop", "photoshop-pro-studio", "ps_workshop_exif_lens_profile_correction_jsx.py"),
        ("Kiểm toán đồng nhất màu album workshop", "photoshop-pro-studio", "ps_workshop_sequence_consistency_auditor.py"),
        ("Trang duyệt ảnh Before After workshop proofing", "photoshop-pro-studio", "ps_workshop_client_proofing_gallery_builder.py"),
        ("MCP batch chunk checkpoint rollback Photoshop", "ps", "ps_mcp_batch_session_orchestrator_and_rollback.py"),
        ("Banner recap story highlights standee workshop", "ps", "ps_workshop_live_banner_and_standee_jsx.py"),
        ("Kiểm toán Alpha SP cutout bị mất", "brand-kit-cutout-vault", "cutout_alpha_repair_and_integrity_auditor.py"),
        ("Caption album workshop Zalo OA alt text", "multi-platform-publish-matrix", "workshop_event_album_caption_and_seo_packer.py"),
        ("Slideshow ảnh workshop theo nhịp BPM CapCut", "capcut-pro-editor", "capcut_workshop_photo_beat_slideshow_builder.py"),
        ("Bàn giao ảnh workshop Web FullRes CT Hằng", "agency-client-deliverables", "workshop_client_handover_zip_and_link_pack.py"),
        # V41 Deep Video Editing (Codex gpt-5.6-sol <=70%)
        ("Cầu nối J-cut L-cut micro fade micro zoom CapCut", "capcut-pro-editor", "capcut_jcut_lcut_and_micro_fade_timeline_surgeon.py"),
        ("Đo non-speech RMS -38 dBFS chống đè nhạc nền có sẵn", "studio-multi-brand-voice-and-bgm-mastering-hub", "multibrand_non_speech_bgm_detector_and_auto_duck_ffgraph.py"),
        ("Dựng sân khấu 3D thô Blender 5.3 khóa góc máy", "blender-3d-ai-cinema", "blender_scene_helper.py"),
    )
    smoke_ok = 0
    for query, expected_top, expected_script in smoke_cases:
        recs = recommend(skills, query)
        if not recs or recs[0][0].slug != expected_top:
            failures += 1
            got = recs[0][0].slug if recs else "NONE"
            print(
                f"  [FAIL] recommend({query!r}) -> {got} (kỳ vọng {expected_top})",
                file=sys.stderr,
            )
            continue
        _, cmd = command_for(recs[0][0], recs[0][1])
        if expected_script and expected_script not in cmd:
            failures += 1
            print(
                f"  [FAIL] command_for({query!r}) -> {cmd} (kỳ vọng {expected_script})",
                file=sys.stderr,
            )
            continue
        smoke_ok += 1
    print(f"recommend_smoke_tests: {smoke_ok}/{len(smoke_cases)} tình huống định tuyến chính xác")

    total_elapsed = time.perf_counter() - t_start
    print(f"total_elapsed: {total_elapsed:.2f}s")
    if failures:
        print(f"SELF_TEST_FAIL ({failures} lỗi)", file=sys.stderr)
        return 1
    print("SELF_TEST_OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Điều phối & kiểm định kho 135 Siêu Kỹ Năng Full Studio V34 Codex Sovereign")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--list", action="store_true", help="Liệt kê 51 kỹ năng, scripts/ và templates/.")
    modes.add_argument("--recommend", metavar="YÊU_CẦU", help="Gợi ý tối đa 3 kỹ năng và lệnh PowerShell.")
    modes.add_argument(
        "--self-test",
        action="store_true",
        help="Kiểm tra py_compile 100% tệp .py, xác minh 51 kỹ năng & chạy --self-test hàng loạt V6/V7/V8/V8.5.",
    )
    args = parser.parse_args(argv)

    try:
        root = find_skills_root()
        if args.self_test:
            return self_test(root)
        skills = discover_skills(root)
        if args.list:
            print_inventory(root, skills)
            return 0

        if not args.recommend.strip():
            parser.error("--recommend cần một yêu cầu có nội dung.")
        results = recommend(skills, args.recommend)
        if not results:
            print("Chưa tìm thấy kỹ năng phù hợp. Dùng --list để tra theo tên kỹ năng.")
        for index, (skill, evidence) in enumerate(results, start=1):
            label, command = command_for(skill, evidence)
            print(f"{index}. {skill.slug} · Khớp {', '.join(evidence)}")
            print(f"   {label}\n   {command}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
