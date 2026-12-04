---
name: "supreme-ai-cinema-director"
description: "Đạo diễn phim ngắn K4, sinh ảnh ChatGPT Plus HTPM, xoay cạn Gemini Pro u/0..u/9 rồi Google Flow Thành phần (<=3 refs), Sora và Blender 3D."
---

# Đại Siêu Kỹ Năng #04 — Tổng Đạo Diễn Phim AI & Sinh Ảnh/Video Đa Tab (K4, Gemini u/0..u/9, Flow, Sora, Blender)

Gộp trọn bộ **`7` mô-đun chuyên sâu** (mã nguồn & tài liệu chi tiết lưu tại `.agents/skills_modules/<tên-mô-đun>/`, nạp theo yêu cầu để tiết kiệm `>90%` điểm mỗi lượt chat).

## Quy Tắc Cốt Lõi
- Tạo ảnh mặc định ChatGPT Plus (Dự án HTPM, tự xóa chat tạm). Tạo video ưu tiên vét cạn 100% Gemini Web Pro `u/0..u/9` rồi mới sang Google Flow chế độ `Thành phần` (`<= 3 @mention`) trên 2–5 tab ngầm `createBackgroundPage`.
- Cấm mô tả hộp sản phẩm trong prompt nếu không truyền ảnh thật `SKU_REF` trong `refs` (ghi rõ mặt bàn trống gọn gàng).
- Đảm bảo `25%–35%` cảnh Toàn `WS/MLS`, giữ trục 180° và đủ chuỗi hành động nhân quả vật lý; tách tạo độc lập `9:16` và `Ngang\16:9`.

## Danh Mục Mô-Đun & Công Cụ Trực Thuộc (`.agents/skills_modules/`)

| Mô-đun (`skills_modules/`) | Số công cụ | Script / Tài nguyên tiêu biểu |
| :--- | :---: | :--- |
| **`k4-chuyen-trong-nha-director`** | 6 | `k4_climax_reversal_beat_timer.py`, `k4_family_conflict_escalation_and_prop_continuity_auditor.py`, `k4_family_moral_resolution_and_cta_weaver.py`, `k4_plot_twist_and_blocking_engine.py`, `k4_prop_and_evidence_tracking_ledger.py` *(+1 khác)* |
| **`phim-ai-flow-prompt`** | 7 | `facial_micro_expression_and_gesture_lexicon.py`, `flow_storyboard_compiler.py`, `k4_character_cast_bible_guard.py`, `lighting_weather_timeofday_continuity_guard.py`, `multi_episode_location_and_prop_bible_builder.py` *(+2 khác)* |
| **`sora-veo-cinematic-director`** | 5 | `broll_product_macro_director.py`, `camera_lens_movement_physics_translator.py`, `golden_hour_and_studio_lighting_setup_library.py`, `product_pour_splash_powder_physics_prompter.py`, `sora_veo_shot_compiler.py` |
| **`short-drama-cliffhanger-series-planner`** | 3 | `five_episode_arc_and_ep_end_open_loop_scorer.py`, `miniseries_arc_and_payoff_planner.py`, `previously_on_recap_5s_opener_builder.py` |
| **`infinite-canvas-parallel-studio`** | 5 | `batch_asset_naming_and_checksum_router.py`, `canvas_brave_batch_orchestrator.py`, `canvas_node_janitor_and_cdp_doctor.py`, `ingredient_ref_image_dedup_and_slot_packer.py`, `prompt_retry_and_moderation_rephraser.py` |
| **`ai-video-account-rotator`** | 4 | `brave_cdp_tab_pool_load_balancer.py`, `daily_generation_cost_and_credit_efficiency_report.py`, `gemini_u0_u9_exhaustion_tracker.py`, `multi_account_quota_scheduler.py` |
| **`blender-3d-ai-cinema`** | 1 | `blender_scene_helper.py` |

## Cách Sử Dụng Nhanh
- Đọc chi tiết chuyên ngành khi cần tại `C:\AI\full studio\.agents\skills_modules\<mô-đun>\SKILL.md`.
- Chạy bất kỳ công cụ Python nào bằng: `C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe -X utf8 "C:\AI\full studio\.agents\skills_modules\<mô-đun>\scripts\<script>.py" --help`.
