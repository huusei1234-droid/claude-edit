#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bộ điều phối & kiểm định kho 47 Siêu Kỹ Năng Full Studio V7."""

from __future__ import annotations

import argparse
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


SKILL_STORE = Path(".agents") / "skills"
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
        148,
        ("tvc-qc-san-pham", "hyperframes", "video-qc-auditor"),
        (
            "tvc sản phẩm",
            "tvc qc sản phẩm",
            "quảng cáo sản phẩm",
            "product tvc",
            "product commercial",
            "silk satin",
            "beat grid",
            "packshot",
            "tvc quảng cáo",
            "endcard bling",
        ),
    ),
    Route(
        144,
        ("tvc-khong-gian-dich-vu", "tvc-qc-san-pham", "hyperframes"),
        (
            "salon",
            "spa",
            "showroom",
            "tvc dịch vụ",
            "tvc không gian",
            "tvc cơ sở",
            "tvc phòng khám",
            "tvc nhà hàng",
            "service tvc",
            "venue commercial",
            "lut nvenc",
            "nvenc_lut_and_flash_sanitizer",
        ),
    ),
    Route(132, ("tvc-qc-san-pham", "tvc-khong-gian-dich-vu", "hyperframes"), AFTER_EFFECTS_KEYWORDS),
    Route(
        140,
        ("podcast-doanh-nhan-bds", "media-use", "video-qc-auditor"),
        ("podcast", "bđs", "bất động sản", "doanh nhân", "real estate", "business interview", "băng ngọc", "podcast_bds_pack_builder"),
    ),
    # --- Hậu kỳ, Đồ họa, Phân tích mẫu & Nghiệm thu ---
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
    Route(134, ("remotion-interactivity", "remotion-saas", "remotion-best-practices"), ("remotion interactivity", "interactive remotion", "remotion player")),
    Route(134, ("remotion-license", "remotion-docs", "remotion-saas"), ("remotion license", "remotion pricing", "giấy phép remotion")),
    Route(134, ("remotion-maps", "remotion-markup", "remotion-best-practices"), ("remotion maps", "remotion map", "bản đồ remotion")),
    Route(134, ("remotion-markup", "remotion-best-practices", "remotion-studio"), ("remotion markup", "remotion effects", "remotion animation")),
    Route(134, ("remotion-multimedia", "remotion-render", "remotion-best-practices"), ("mediabunny", "remotion multimedia")),
    Route(134, ("remotion-render", "remotion-studio", "remotion-best-practices"), ("remotion render", "render remotion", "xuất video remotion")),
    Route(134, ("remotion-saas", "remotion-interactivity", "remotion-best-practices"), ("remotion saas", "app remotion")),
    Route(134, ("remotion-studio", "remotion-render", "remotion-best-practices"), ("remotion studio", "remotion preview", "xem trước remotion")),
    Route(134, ("remotion-upgrade", "remotion-docs", "remotion-best-practices"), ("remotion upgrade", "upgrade remotion", "nâng cấp remotion")),
    Route(
        104,
        ("remotion-best-practices", "remotion-create", "remotion-studio"),
        ("remotion", "remotion safezone", "remotion scaffold", "remotion 9:16", "blur-focus remotion", "drop-bounce remotion", "remotion_safezone_scaffold"),
    ),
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


# 17 script V7 cốt lõi + toàn bộ script khởi động chính của các kỹ năng V6/V7.
PYTHON_ENTRY_POINTS = {
    "agency-client-deliverables": ("build_agency_pack.py", "--self-test"),
    "an-vuong-daily-autopilot": ("avpm_autopilot_guard.py", "--self-test"),
    "capcut-pro-editor": ("capcut_draft_doctor_and_safezone.py", "--self-test"),
    "dao-ly-storytelling-vf": ("dao_ly_shot_cadence_planner.py", "--self-test"),
    "figma": ("figma_tokens_to_brandkit.py", "--self-test"),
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
    "remotion-to-hyperframes": ("tsx_to_hf_mapper.py", "--self-test"),
    "reverse-any-video": ("video_dna_reverse_engineer.py", "--self-test"),
    "slideshow": ("agency_pitch_deck_builder.py", "--self-test"),
    "style-sampling": ("episode_dna_cloner.py", "--self-test"),
    "talking-head-ngoi-ban": ("ngoi_ban_v6_validator_and_planner.py", "--episode", "1"),
    "talking-head-v3": ("talking_head_v3_master_pipeline.py", "--self-test"),
    "tvc-khong-gian-dich-vu": ("nvenc_lut_and_flash_sanitizer.py", "--self-test"),
    "video-qc-auditor": ("forensic_qc_analyzer.py", "--self-test"),
    "viet-han-video-ban-hang": ("master_ads_loudness_11lufs.py", "--help"),
    "voice-studio-omnivoice-master": ("vo_24fps_grid_and_de_repeat.py", "--self-test"),
}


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

EXPECTED_MIN_SKILLS = 47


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


def command_for(skill: Skill, evidence: tuple[str, ...]) -> tuple[str, str]:
    entry = PYTHON_ENTRY_POINTS.get(skill.slug)
    if entry and f"scripts/{entry[0]}" in skill.scripts:
        script = skill.guide.parent / "scripts" / entry[0]
        args = " ".join(arg if arg.startswith("--") else powershell_literal(arg) for arg in entry[1:])
        label = {"--self-test": "Tự kiểm tra", "--help": "Xem cách dùng CLI"}.get(entry[1], "Chạy mẫu")
        return label, f"& {powershell_literal(sys.executable)} -X utf8 {powershell_literal(script)} {args}"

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

    mjs = "scripts/create-template-skill.mjs"
    if skill.slug == "openai-template-creator" and mjs in skill.scripts:
        return (
            "Mở hướng dẫn tạo template skill (Node .mjs)",
            f"Get-Content -LiteralPath {powershell_literal(skill.guide)} -Encoding UTF8",
        )

    return "Mở hướng dẫn quy trình", f"Get-Content -LiteralPath {powershell_literal(skill.guide)} -Encoding UTF8"


def print_inventory(root: Path, skills: dict[str, Skill]) -> None:
    print(f"Kho Full Studio V7 · {len(skills)} kỹ năng · {root}")
    for skill in skills.values():
        label = skill.slug if skill.name == skill.slug else f"{skill.slug}  [{skill.name}]"
        print(f"\n{label}\n  {skill.description}")
        for folder, files in (("scripts", skill.scripts), ("templates", skill.templates)):
            print(f"  {folder}/ ({len(files)})")
            for file in files:
                print(f"    {file}")


def _discover_self_test_scripts(root: Path) -> list[Path]:
    found: dict[Path, Path] = {}
    for rel in REQUIRED_V7_SCRIPTS:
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

    # 1. Kiểm tra phát hiện đủ 47/47 kỹ năng & hợp lệ YAML frontmatter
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

    # Kiểm tra mọi slug trong ROUTES và PYTHON_ENTRY_POINTS đều tồn tại và tất cả kỹ năng đều định tuyến được
    missing_route_slugs = sorted(
        {slug for route in ROUTES for slug in route.skills if slug not in skills}
    )
    missing_entry_slugs = sorted(slug for slug in PYTHON_ENTRY_POINTS if slug not in skills)
    routed_slugs = {slug for route in ROUTES for slug in route.skills}
    unrouted_skills = sorted(slug for slug in skills if slug not in routed_slugs)
    if missing_route_slugs or missing_entry_slugs or unrouted_skills:
        failures += 1
        print(
            f"[FAIL] Định tuyến lệch: missing_route={missing_route_slugs}, "
            f"missing_entry={missing_entry_slugs}, unrouted={unrouted_skills}",
            file=sys.stderr,
        )
    else:
        print(f"routing_coverage: {len(routed_slugs)}/{len(skills)} kỹ năng có Route riêng ({len(ROUTES)} luật)")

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

    # 3. Kiểm tra 17/17 script V7 bắt buộc tồn tại
    missing_v7 = [rel for rel in REQUIRED_V7_SCRIPTS if not (root / rel).is_file()]
    if missing_v7:
        failures += len(missing_v7)
        for rel in missing_v7:
            print(f"[FAIL] Thiếu script V7 bắt buộc: {rel}", file=sys.stderr)
    print(
        f"v7_required_scripts: {len(REQUIRED_V7_SCRIPTS) - len(missing_v7)}/{len(REQUIRED_V7_SCRIPTS)} script V7 tồn tại"
    )

    # 4. Chạy --self-test hàng loạt trên toàn bộ script V6/V7
    test_scripts = _discover_self_test_scripts(root)
    script_passed = 0
    script_total = len(test_scripts)
    print(f"batch_self_test: bắt đầu chạy {script_total} script V6/V7...")
    for script in test_scripts:
        rel = script.relative_to(root).as_posix()
        if not script.is_file():
            failures += 1
            print(f"  [FAIL] {rel} (không tồn tại)", file=sys.stderr)
            continue
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(script), "--self-test"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=90,
            )
            dt = time.perf_counter() - t0
            combined = f"{proc.stdout}\n{proc.stderr}"
            if proc.returncode == 0 and "SELF_TEST_OK" in combined:
                script_passed += 1
                print(f"  [PASS] {rel} ({dt:.2f}s)")
            else:
                failures += 1
                tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
                print(
                    f"  [FAIL] {rel} rc={proc.returncode} ({dt:.2f}s) · {' | '.join(tail)}",
                    file=sys.stderr,
                )
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"  [FAIL] {rel}: {exc}", file=sys.stderr)

    print(f"script_self_tests: {script_passed}/{script_total} script V6/V7 PASS")

    # 5. Kiểm tra định tuyến nhanh (--recommend smoke check) cho các luồng trọng yếu V7
    smoke_cases = (
        ("Ngồi bàn HTPM, dựng video tư vấn dọc", "talking-head-ngoi-ban"),
        ("HTPM K6 Ngọc Long Hoàn cutout SP", "htpm-k6-master-producer"),
        ("Voice Studio OmniVoice THANH THANH TVC cắt lặp 24fps", "voice-studio-omnivoice-master"),
        ("Dựng video Đạo lý chữa lành vf cỡ cảnh T Tr C", "dao-ly-storytelling-vf"),
        ("Kiểm định xuất bản đa nền tảng TikTok Reels Shorts", "multi-platform-publish-matrix"),
        ("Remotion safezone blur-focus 9:16", "remotion-best-practices"),
        ("Remotion captions phụ đề phát sáng giữ màu", "remotion-captions"),
        ("Photoshop MCP recipe eye_socket_guard harmonize", "ps"),
        ("Figma design tokens sang brandkit css", "figma"),
        ("Tìm kho 448 hiệu ứng offline HyperFrames", "hyperframes-registry"),
        ("Xuất slide HTML pitch deck khách hàng", "slideshow"),
        ("Xuất bảng tính KPI ngân sách Ads ROAS tồn kho SKU", "openai-xlsx"),
        ("Xuất biên bản nghiệm thu PDF từ qc_pass.json", "openai-pdf"),
        ("Soạn hợp đồng báo giá kịch bản 3 cột docx", "openai-docx"),
        ("Tạo PowerPoint storyboard chiến dịch pptx", "openai-pptx"),
        ("HyperFrames render preflight kiểm tra font", "hyperframes-cli"),
        ("Chuyển file tsx Remotion sang HyperFrames HTML", "remotion-to-hyperframes"),
        ("Nhân bản DNA tập phim mới từ blueprint", "style-sampling"),
        ("Kiểm duyệt forensic batch qc video", "video-qc-auditor"),
    )
    smoke_ok = 0
    for query, expected_top in smoke_cases:
        recs = recommend(skills, query)
        if recs and recs[0][0].slug == expected_top:
            smoke_ok += 1
        else:
            failures += 1
            got = recs[0][0].slug if recs else "NONE"
            print(
                f"  [FAIL] recommend({query!r}) -> {got} (kỳ vọng {expected_top})",
                file=sys.stderr,
            )
    print(f"recommend_smoke_tests: {smoke_ok}/{len(smoke_cases)} tình huống định tuyến chính xác")

    total_elapsed = time.perf_counter() - t_start
    print(f"total_elapsed: {total_elapsed:.2f}s")
    if failures:
        print(f"SELF_TEST_FAIL ({failures} lỗi)", file=sys.stderr)
        return 1
    print("SELF_TEST_OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Điều phối & kiểm định kho 47 Siêu Kỹ Năng Full Studio V7.")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--list", action="store_true", help="Liệt kê 47 kỹ năng, scripts/ và templates/.")
    modes.add_argument("--recommend", metavar="YÊU_CẦU", help="Gợi ý tối đa 3 kỹ năng và lệnh PowerShell.")
    modes.add_argument(
        "--self-test",
        action="store_true",
        help="Kiểm tra py_compile 100% tệp .py, xác minh 47 kỹ năng & chạy --self-test hàng loạt V6/V7.",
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
