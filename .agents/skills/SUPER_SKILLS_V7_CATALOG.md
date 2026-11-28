# Cẩm Nang 47 Siêu Kỹ Năng Full Studio V7 Tối Thượng

Kho kỹ năng trung tâm tại `C:\AI\full studio\.agents\skills\` đã được nâng cấp từ **43 kỹ năng V6** lên **47 Siêu Kỹ Năng V7** (bổ sung **4 kỹ năng chuyên biệt mới** + **13 công cụ CLI V7 nâng cấp cho các kỹ năng hiện có** = **17 công cụ Python V7 mới** cùng bộ kiểm định tự động hàng loạt `--self-test`).

---

## 1. Khởi Động Nhanh Bằng PowerShell (1 Dòng)

Chạy từ thư mục làm việc `C:\AI\full studio` (hoặc bất kỳ đâu với đường dẫn tuyệt đối):

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$router = 'C:\AI\full studio\.agents\skills\studio_skill_router.py'
$skills = 'C:\AI\full studio\.agents\skills'

# Liệt kê đủ 47/47 kỹ năng, scripts/ và templates/
& $py -X utf8 $router --list

# Định tuyến gợi ý tối đa 3 kỹ năng + lệnh chạy ngay cho từng yêu cầu
& $py -X utf8 $router --recommend 'HTPM K6 Ngọc Long Hoàn, ngồi bàn tư vấn dọc'
& $py -X utf8 $router --recommend 'Voice Studio OmniVoice cắt lặp Whisper căn lưới 24fps'
& $py -X utf8 $router --recommend 'Dựng video đạo lý storytelling vf cỡ cảnh T Tr C'
& $py -X utf8 $router --recommend 'Kiểm định xuất bản đa nền tảng TikTok Reels Shorts Ngang'

# Kiểm định toàn kho 47 kỹ năng: py_compile 100% file .py + chạy --self-test hàng loạt V6/V7
& $py -X utf8 $router --self-test
```

| Chế độ Router | Công dụng |
| --- | --- |
| `--list` | Quét `*/SKILL.md`, kiểm tra YAML frontmatter, liệt kê trọn vẹn 47 kỹ năng cùng toàn bộ `scripts/` và `templates/`. |
| `--recommend "<yêu cầu>"` | Khớp thông minh tiếng Việt (có dấu & không dấu) lẫn tiếng Anh cho đủ 47/47 kỹ năng, trả Top 3 kỹ năng + câu lệnh PowerShell chạy thẳng. |
| `--self-test` | Kiểm tra đủ ≥ 47 kỹ năng, phủ Route 100%, `py_compile` 100% tệp `.py`, xác minh tồn tại 17 script V7 mới nhất, chạy `--self-test` hàng loạt toàn bộ script V6/V7 và kiểm thử định tuyến rồi in `SELF_TEST_OK`. |

---

## 2. Bản Đồ Tổng Quan 47 Siêu Kỹ Năng V7 (Chia 5 Nhóm)

| Nhóm chuyên môn | Số lượng | Điểm nhấn nâng cấp V7 |
| --- | :---: | --- |
| **1. Sản Xuất Nội Dung, Thương Hiệu & Đa Nền Tảng** | **13** | Thêm 3 siêu kỹ năng mới: `htpm-k6-master-producer`, `dao-ly-storytelling-vf`, `multi-platform-publish-matrix` |
| **2. Giọng Đọc AI, Hậu Kỳ, Đồ Họa & Kiểm Duyệt** | **9** | Thêm `voice-studio-omnivoice-master` + nâng cấp V7 cho `ps`, `style-sampling`, `video-qc-auditor` (`--batch-dir`) |
| **3. HyperFrames, Figma & Trình Chiếu HTML** | **5** | Nâng cấp V7 cho `hyperframes-cli` (Preflight), `hyperframes-registry` (448 offline pack), `figma` (Tokens→BrandKit), `slideshow` (HTML Pitch Deck) |
| **4. Hệ Sinh Thái Remotion & Chuyển Đổi Sang HyperFrames** | **14** | Nâng cấp V7 cho `remotion-best-practices` (Safe-Zone Scaffold), `remotion-captions` (Word-Glow), `remotion-to-hyperframes` (TSX→HF Mapper) |
| **5. Văn Phòng, Tài Chính, Hợp Đồng & Mẫu Tái Sử Dụng** | **6** | Nâng cấp V7 cho `openai-xlsx` (KPI/ROAS/SKU), `openai-pdf` (Biên bản QC A4), `openai-docx` (Kịch bản 3 cột + Hợp đồng), `openai-pptx` (Storyboard PPTX) |
| **TỔNG CỘNG** | **47** | **100% nhận diện trong `studio_skill_router.py` · 100% qua kiểm định `--self-test`** |

---

## 3. Danh Mục Chi Tiết Trọn Vẹn 47 Siêu Kỹ Năng V7

> Dùng sẵn biến `$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'` và `$skills = 'C:\AI\full studio\.agents\skills'` khi chạy các câu lệnh 1 dòng bên dưới.

### Nhóm 1 · Sản Xuất Nội Dung, Thương Hiệu & Đa Nền Tảng (13 Kỹ Năng)

| # | Tên kỹ năng (`slug`) | Phiên bản | Được lợi gì khi dùng? | Câu lệnh gọi nhanh 1 dòng |
| :---: | --- | :---: | --- | --- |
| **01** | `htpm-k6-master-producer` | **Mới V7** | Khóa cứng 100% ảnh hộp/lọ sản phẩm thật `SP_*_CUTOUT.png` cho toàn bộ SKU Hằng Thu Pharma (0% hộp trắng AI), tự khớp tên SKU theo kịch bản, ép chuẩn đặt tên `<YYMMDD> HTPM ... final.mp4` và kiểm lỗi lưu phẳng theo ngày (cấm thư mục con bài lẻ, bản 16:9 vào `Ngang\`). | `& $py -X utf8 "$skills\htpm-k6-master-producer\scripts\htpm_sku_and_delivery_guard.py" --match-sku "Ngọc Long Hoàn" --format-name --date 261128 --title "Ngọc Long Hoàn"` |
| **02** | `dao-ly-storytelling-vf` | **Mới V7** | Tự động quy hoạch nhịp cỡ cảnh `T → Tr → C → Tr → T` cho video Storytelling/Đạo lý/Chữa lành (giữ 25–35% cảnh Toàn mở không gian, 0% jump-cut cùng cỡ), đo `non-speech RMS > -38 dBFS` để không đè chồng nhạc nền, khóa 5 Vùng Đen Cấm 9:16 và xuất EDL/project `vf` chạy GPU `h264_nvenc`. | `& $py -X utf8 "$skills\dao-ly-storytelling-vf\scripts\dao_ly_shot_cadence_planner.py" --self-test` |
| **03** | `multi-platform-publish-matrix` | **Mới V7** | Kiểm định 100% gói bàn giao trước khi đăng TikTok, Facebook Reels, YouTube Shorts, YouTube 16:9 (`Ngang\`) và TV Showroom: bắt lỗi tên `_FINAL.mp4`, kiểm vân tay `SHA-256` trong `.qc_pass.json`, đối chiếu `-14.0 LUFS` hữu cơ / `-11.0 LUFS` Ads và tự sinh bộ Caption + Hashtags chuẩn SEO. | `& $py -X utf8 "$skills\multi-platform-publish-matrix\scripts\platform_delivery_validator.py" --self-test` |
| **04** | `agency-client-deliverables` | **V6 Pro** | Tự động đóng gói trọn bộ hồ sơ bàn giao khách hàng chuẩn Agency: Kế hoạch nội dung 3-Hook, Media Plan Excel có công thức, danh mục video ngang/dọc và báo cáo nghiệm thu cho HTPM, AVPM, Việt Hàn, Salon, BĐS. | `& $py -X utf8 "$skills\agency-client-deliverables\scripts\build_agency_pack.py" --self-test` |
| **05** | `an-vuong-daily-autopilot` | **V6 Pro** | Tự động hóa sản xuất hằng ngày cho An Vượng Pharma (Chị Hậu): xoay vòng 16 bộ trang phục bằng SQLite không trùng lặp, rà lỗi từ cấm/sai bước pha sản phẩm trong kịch bản và prompt poster. | `& $py -X utf8 "$skills\an-vuong-daily-autopilot\scripts\avpm_autopilot_guard.py" --self-test` |
| **06** | `viet-han-video-ban-hang` | **V6 Pro** | Áp chuẩn chuyển đổi y tế từ 17 video thực chiến Việt Hàn – Thiện Trang: Hook 3s nỗi đau/neo giá 3 tầng, lưới Bento 5–6 ô B-Roll, phụ đề 2 màu Xanh–Đỏ viền trắng không che khung và master âm lượng quảng cáo `-11.0 LUFS`. | `& $py -X utf8 "$skills\viet-han-video-ban-hang\scripts\master_ads_loudness_11lufs.py" --help` |
| **07** | `tvc-qc-san-pham` | **V6 Pro** | Đạo diễn TVC sản phẩm cao cấp trên Beat-Grid `0.92s`, chữ 3D vàng kim / Silk-Satin (qua After Effects 2027 Lossless Alpha hoặc HyperFrames), Portal Transition và End-Card Lockup chuẩn nhãn hàng lớn. | `& "C:\Program Files\Adobe\Adobe After Effects 2027\Support Files\AfterFX.exe" -r "$skills\tvc-qc-san-pham\scripts\ae2027_luxury_tvc_builder.jsx"` |
| **08** | `tvc-khong-gian-dich-vu` | **V6 Pro** | Đẩy chất lượng TVC salon, spa, phòng khám, showroom lên chuẩn màn hình TV 1080p: áp 3D LUT `.cube` đồng bộ màu với CapCut Beauty Round-Trip bằng GPU NVENC và tự cắt sạch nháy sáng/đen biên chuyển cảnh. | `& $py -X utf8 "$skills\tvc-khong-gian-dich-vu\scripts\nvenc_lut_and_flash_sanitizer.py" --self-test` |
| **09** | `talking-head-ngoi-ban` | **V6 Pro** | Dựng video chuyên gia ngồi bàn tư vấn kiểu Chị Hằng HTPM: giữ 0px dịch chuyển khung mẫu, tách RVM đặt thẻ bài B-Roll & icon sau vai, hộp Hook vàng 3s đầu, tắt phụ đề dưới khi chữ đỉnh đầu bật và tắt sạch BGM. | `& $py -X utf8 "$skills\talking-head-ngoi-ban\scripts\ngoi_ban_v6_validator_and_planner.py" --episode 1` |
| **10** | `talking-head-v3` | **V6 Pro** | Dựng Talking Head dọc Dược sĩ (BOJOMI/LT PLUS V3): tách nền RVM giữ phòng thật, lập 4 cảnh Split B-Roll 2 lớp không méo hình, kiểm vùng an toàn phụ đề từng từ và phối BGM C-Major `-14.0 LUFS`. | `& $py -X utf8 "$skills\talking-head-v3\scripts\talking_head_v3_master_pipeline.py" --self-test` |
| **11** | `kobe-motion-talking-head` | **V6 Pro** | Sinh ngay dàn ý 10 kịch bản liên hoàn 3-Hook (Pain / Desire / Contrarian) và dựng sân khấu Talking Head × Motion Graphics (Dark Cyber / Light Pastel SaaS + Circle PiP + chữ lớn sau đầu, không karaoke). | `& $py -X utf8 "$skills\kobe-motion-talking-head\scripts\plan_10_scripts_3hooks.py" --topic "Tư vấn chuyên gia"` |
| **12** | `podcast-doanh-nhan-bds` | **V6 Pro** | Dựng podcast & trích đoạn dọc cho doanh nhân/BĐS: tự đo RMS khoảng nghỉ để cấm đè BGM nếu gốc đã có nhạc nền, đồng thời gợi ý cặp font tiêu đề kép quầng sáng Băng Ngọc + Chữ ký tiếng Việt. | `& $py -X utf8 "$skills\podcast-doanh-nhan-bds\scripts\podcast_bds_pack_builder.py" --self-test` |
| **13** | `phim-ai-flow-prompt` | **V6 Pro** | Kiểm tra tính liên tục nhân vật/bối cảnh (K4, drama gia đình, cổ trang) và biên dịch kịch bản thành 2 batch prompt Google Flow độc lập (`9:16` và `16:9` trong `Ngang\`) đúng chế độ Thành phần. | `& $py -X utf8 "$skills\phim-ai-flow-prompt\scripts\flow_storyboard_compiler.py" --help` |

### Nhóm 2 · Giọng Đọc AI, Hậu Kỳ, Đồ Họa & Kiểm Duyệt (9 Kỹ Năng)

| # | Tên kỹ năng (`slug`) | Phiên bản | Được lợi gì khi dùng? | Câu lệnh gọi nhanh 1 dòng |
| :---: | --- | :---: | --- | --- |
| **14** | `voice-studio-omnivoice-master` | **Mới V7** | Làm chủ Voice Studio (`127.0.0.1:3900`, profile `THANH THANH TVC` `78ef243f`), tối ưu khởi động nhanh trên ổ HDD (`runtimeSpecsReady`), chuẩn hóa giọng `-14.0 LUFS`, căn câu thoại vào lưới `24fps` (`0.25s = 6 frames`) cho TVC và cắt sạch 100% lặp từ `1..5-gram` Whisper kèm `25ms` micro-fade. | `& $py -X utf8 "$skills\voice-studio-omnivoice-master\scripts\vo_24fps_grid_and_de_repeat.py" --self-test` |
| **15** | `media-use` | **V6 Pro** | Phối Voice, Tactile Micro-SFX đúng frame va chạm (chặn tuyệt đối SFX ồn rẻ tiền) và Dynamic Ducking BGM qua FFmpeg; kèm bộ công cụ Node tách nền, dither, transcribe và xử lý media cho HyperFrames. | `& $py -X utf8 "$skills\media-use\scripts\studio_audio_sfx_mixer.py" --self-test` |
| **16** | `capcut-pro-editor` | **V6 Pro** | "Bác sĩ" sửa nhanh dự án `draft_content.json` CapCut Desktop: kiểm tra & kéo mọi text/sticker về trong vùng an toàn 9:16, bơm Micro-Zoom Ken Burns + Micro-Fade chống tiếng bụp thoại và tìm lại media mất link. | `& $py -X utf8 "$skills\capcut-pro-editor\scripts\capcut_draft_doctor_and_safezone.py" --self-test` |
| **17** | `premiere-pro-master-editor` | **V6 Pro** | Cầu nối dựng timeline đa tầng giữa Full Studio và Adobe Premiere Pro (FCP 7 XML `xmeml` + Premiere MCP), bảo toàn nhịp bậc thang Audio, marker cú cắt và chuẩn âm lượng `-14.0 LUFS`. | `& $py -X utf8 "$skills\premiere-pro-master-editor\scripts\premiere_xml_and_qc_bridge.py" --self-test` |
| **18** | `photoshop-pro-studio` | **V6 Pro** | Retouch chân dung & ảnh sản phẩm hàng loạt chuẩn Studio (khóa 100% vùng mắt không méo mí, giữ 96% lỗ chân lông thật, chuẩn màu ICC sRGB, tách nền BiRefNet, chuẩn hóa kích thước PNG và xuất PSD 4 nhóm ExtendScript). | `& $py -X utf8 "$skills\photoshop-pro-studio\scripts\ps2026_commercial_batch_studio.py" --self-test` |
| **19** | `ps` | **Nâng cấp V7** | Điều khiển trực tiếp Photoshop 2026 qua Photoshop-MCP-IMT (`ps_batch`, `ps_recipe`, Generative Fill/Harmonize) với bộ sinh JSON công thức V7 tự động khóa `eye_socket_guard`, gắn sRGB, chặn lệnh đóng/gộp làm mất file mở của người dùng. | `& $py -X utf8 "$skills\ps\scripts\ps_mcp_recipe_generator.py" --self-test` |
| **20** | `reverse-any-video` | **V6 Pro** | Bóc tách tự động video tham khảo bằng OpenCV/FFmpeg ra `reverse_blueprint.json`: từng điểm cắt, độ dài shot, chuyển động máy (`STATIC`/`PUSH_IN`/`PAN`), bảng 5 màu HEX và đường ánh sáng để dựng lại chính xác từng frame. | `& $py -X utf8 "$skills\reverse-any-video\scripts\video_dna_reverse_engineer.py" --self-test` |
| **21** | `style-sampling` | **Nâng cấp V7** | Nhân bản DNA nhịp cắt, chuyển động camera, bảng 5 màu HEX và nhịp Micro-SFX từ `reverse_blueprint.json` sang dàn ý tập phim mới hoàn chỉnh cho HTPM, An Vượng, Việt Hàn, Salon hoặc BĐS mà vẫn khóa chuẩn vùng an toàn 9:16. | `& $py -X utf8 "$skills\style-sampling\scripts\episode_dna_cloner.py" --self-test` |
| **22** | `video-qc-auditor` | **Nâng cấp V7** | Trạm kiểm duyệt độc lập cuối cùng trước khi bàn giao: soi forensic từng frame (lỗi đen/nháy trắng, letterbox, lặp từ, đứt đuôi audio), hỗ trợ quét 1 lệnh cả thư mục 5–10 video (`--batch-dir`) và kiểm chuẩn tên `<YYMMDD> <Brand> ... final.mp4`. | `& $py -X utf8 "$skills\video-qc-auditor\scripts\forensic_qc_analyzer.py" --self-test` |

### Nhóm 3 · HyperFrames, Figma & Trình Chiếu HTML (5 Kỹ Năng)

| # | Tên kỹ năng (`slug`) | Phiên bản | Được lợi gì khi dùng? | Câu lệnh gọi nhanh 1 dòng |
| :---: | --- | :---: | --- | --- |
| **23** | `hyperframes` | **V6 Pro** | Nắm trọn Render Contract 12 điều của HyperFrames và dùng kiểm toán tĩnh HTML để phát hiện sớm chữ vượt 5 Vùng Đen Cấm 9:16, thiếu hiệu ứng mở nét quang học hay lặp vô hạn trước khi render nặng. | `& $py -X utf8 "$skills\hyperframes\scripts\hyperframes_stage_auditor.py" --self-test` |
| **24** | `hyperframes-cli` | **Nâng cấp V7** | Kiểm tra Pre-Flight toàn diện trước khi bấm render HyperFrames: xác thực FPS/duration trong `index.html`, bắt font tiếng Việt thiếu dấu từ `fonts_tvc_vi`, phát hiện đường dẫn asset đứt gãy, cảnh báo vùng an toàn 9:16 và kiểm dung lượng ổ cứng trống. | `& $py -X utf8 "$skills\hyperframes-cli\scripts\hyperframes_render_preflight.py" --self-test` |
| **25** | `hyperframes-registry` | **Nâng cấp V7** | Tra cứu chớp nhoáng kho offline **448 hiệu ứng** (210 blocks + 238 components: 3D Three.js, Apple Liquid Glass, Shaders, Text Kinetic, Transitions) chỉ bằng mô tả tiếng Việt/Anh và lấy ngay lệnh chép code về dự án không cần Internet. | `& $py -X utf8 "$skills\hyperframes-registry\scripts\offline_pack_finder.py" --self-test` |
| **26** | `figma` | **Nâng cấp V7** | Biến link/token Figma thành tài sản video HyperFrames chuẩn xác và chuyển tự động Figma Design Tokens JSON (W3C DTCG, Tokens Studio, REST API) sang `brand_guidelines.json` + `brand-tokens.css` kèm dải `5-stop Silk/Gold Gradient` và cảnh báo tương phản WCAG. | `& $py -X utf8 "$skills\figma\scripts\figma_tokens_to_brandkit.py" --self-test` |
| **27** | `slideshow` | **Nâng cấp V7** | Xuất ngay bộ Slide Pitch Deck HTML5 thuyết trình chiến dịch khách hàng chạy offline bằng 1 tệp duy nhất (3 giao diện sang trọng, 8 layout Agency, nhúng `<video controls>`, phím mũi tên/Space và ngăn kéo Speaker Notes phím `S`). | `& $py -X utf8 "$skills\slideshow\scripts\agency_pitch_deck_builder.py" --self-test` |

### Nhóm 4 · Hệ Sinh Thái Remotion & Chuyển Đổi Sang HyperFrames (14 Kỹ Năng)

| # | Tên kỹ năng (`slug`) | Phiên bản | Được lợi gì khi dùng? | Câu lệnh gọi nhanh 1 dòng |
| :---: | --- | :---: | --- | --- |
| **28** | `remotion-best-practices` | **Nâng cấp V7** | Điều hướng toàn bộ hệ sinh thái Remotion và sinh tức thì bộ khung `.tsx` dọc `1080×1920 @ 30fps` khóa sẵn 5 Vùng Đen Cấm TikTok/Reels, hiệu ứng `Bidirectional Blur-Focus`, `Drop-Bounce + Landing Ripple` và chữ `5-stop Specular Gradient`. | `& $py -X utf8 "$skills\remotion-best-practices\scripts\remotion_safezone_scaffold.py" --self-test` |
| **29** | `remotion-captions` | **Nâng cấp V7** | Tự động tạo component phụ đề từng từ phát sáng giữ màu (`Word-Glow Keep-Color`) chuẩn Face-Safe & Box-Safe trong vùng an toàn 9:16 từ JSON Whisper hoặc `@remotion/captions`, tự né mặt và hộp sản phẩm. | `& $py -X utf8 "$skills\remotion-captions\scripts\remotion_word_glow_builder.py" --self-test` |
| **30** | `remotion-to-hyperframes` | **Nâng cấp V7** | Phân tích tệp `.tsx` Remotion (`AbsoluteFill`, `Sequence`, `spring`, `interpolate`, `Audio`) và ánh xạ tự động sang khung xương HTML/GSAP `data-timeline` của HyperFrames kèm `lint_source.py` kiểm lỗi trước khi dựng. | `& $py -X utf8 "$skills\remotion-to-hyperframes\scripts\tsx_to_hf_mapper.py" --self-test` |
| **31** | `remotion-create` | **Core** | Khởi tạo nhanh dự án Remotion mới hoặc thêm Composition đúng cấu trúc chuẩn `remotion.config.ts` mà không sai phiên bản gói. | `& $py -X utf8 $router --recommend "remotion-create"` |
| **32** | `remotion-markup` | **Core** | Chuẩn hóa viết JSX/React cho video (`interpolate`, `spring`, tách lớp `<Sequence>`, 3D Three.js, hiệu ứng hình khối) tránh lỗi giật khung hoặc render không xác định. | `& $py -X utf8 $router --recommend "remotion-markup"` |
| **33** | `remotion-maps` | **Core** | Dựng bản đồ động, đường bay 3D và camera zoom theo tọa độ GeoJSON/MapLibre phục vụ video bất động sản, logistics và kể chuyện dữ liệu. | `& $py -X utf8 $router --recommend "remotion-maps"` |
| **34** | `remotion-multimedia` | **Core** | Đọc metadata (FPS, độ phân giải, thời lượng), cắt/trộn âm thanh và xử lý video/ảnh bằng Mediabunny trong pipeline Remotion không bị lệch tiếng. | `& $py -X utf8 $router --recommend "remotion-multimedia"` |
| **35** | `remotion-interactivity` | **Core** | Thiết kế props schema với `zod` và cấu trúc `<Player>` tương tác để chỉnh sửa trực tiếp nội dung, màu sắc, text video theo thời gian thực. | `& $py -X utf8 $router --recommend "remotion-interactivity"` |
| **36** | `remotion-studio` | **Core** | Mở và vận hành Remotion Studio xem trước từng khung hình, kiểm tra props tương tác và debug hiệu năng render trước khi xuất hàng loạt. | `& $py -X utf8 $router --recommend "remotion-studio"` |
| **37** | `remotion-render` | **Core** | Xuất video MP4 chuẩn H.264/H.265 hoặc xuất **ProRes 4444 / WebM trong suốt (Alpha Channel)** để kéo thả đè trực tiếp lên timeline CapCut & Premiere. | `& $py -X utf8 $router --recommend "remotion-render"` |
| **38** | `remotion-saas` | **Core** | Tích hợp hệ thống render video tự động hàng loạt từ dữ liệu vào ứng dụng Web/API (Lambda, Cloud Run, Express, Node renderer). | `& $py -X utf8 $router --recommend "remotion-saas"` |
| **39** | `remotion-docs` | **Core** | Tra cứu nhanh API chuẩn, hook và thông số chính thức của Remotion 4.x đúng phiên bản đang cài, tránh dùng cú pháp cũ lỗi thời. | `& $py -X utf8 $router --recommend "remotion-docs"` |
| **40** | `remotion-license` | **Core** | Kiểm tra rõ điều khoản miễn phí vs thương mại, quy mô công ty và chi phí bản quyền Remotion trước khi triển khai cho khách hàng doanh nghiệp. | `& $py -X utf8 $router --recommend "remotion-license"` |
| **41** | `remotion-upgrade` | **Core** | Nâng cấp đồng bộ phiên bản Remotion cùng toàn bộ `@remotion/*` và Mediabunny liên quan để tránh xung đột dependency khi build. | `& $py -X utf8 $router --recommend "remotion-upgrade"` |

### Nhóm 5 · Văn Phòng, Tài Chính, Hợp Đồng & Mẫu Tái Sử Dụng (6 Kỹ Năng)

| # | Tên kỹ năng (`slug`) | Phiên bản | Được lợi gì khi dùng? | Câu lệnh gọi nhanh 1 dòng |
| :---: | --- | :---: | --- | --- |
| **42** | `openai-xlsx` | **Nâng cấp V7** | Tự động xuất bảng tính Excel 4 sheet điều hành Studio/Agency (`Tong_Quan_KPI`, `Ngan_Sach_Ads_ROAS`, `Ton_Kho_SKU`, `Lich_San_Xuat_Video`) chuẩn VNĐ, đóng băng tiêu đề, biểu đồ và **100% công thức Excel động** (có fallback SpreadsheetML XML). | `& $py -X utf8 "$skills\openai-xlsx\scripts\studio_kpi_financial_sheet.py" --self-test` |
| **43** | `openai-pdf` | **Nâng cấp V7** | Đọc thẳng `.qc_pass.json` (và `.qc_audit.json`) từ `video-qc-gate` để xuất **Biên Bản Nghiệm Thu Chất Lượng Video `.pdf` chuẩn A4** sang trọng (con dấu ĐẠT/KHÔNG ĐẠT, SHA-256, 8 tiêu chí kiểm duyệt) bằng kiến trúc 3 tầng luôn tạo PDF hợp lệ 100%. | `& $py -X utf8 "$skills\openai-pdf\scripts\qc_certificate_pdf_exporter.py" --self-test` |
| **44** | `openai-docx` | **Nâng cấp V7** | Sinh file Word `.docx` chuẩn Agency (không cần `python-docx` vẫn xuất OOXML zip hợp lệ 100%) gồm **Kịch bản Quay Dựng 3 Cột** + **Đề xuất Báo giá / Hợp đồng tiếng Việt có dấu**, kèm trọn bộ công cụ kiểm tra/sửa/render DOCX. | `& $py -X utf8 "$skills\openai-docx\scripts\client_contract_and_script_docx.py" --self-test` |
| **45** | `openai-pptx` | **Nâng cấp V7** | Sinh file PowerPoint `.pptx` chuyên nghiệp (Slide Cover, Mục tiêu & Hook 3 Tầng, Storyboard Phân cảnh TVC/Phim, KPI Dự kiến — xuất chuẩn OOXML zip mở thẳng PowerPoint/Google Slides 100%) cùng bộ kiểm toán layout slide. | `& $py -X utf8 "$skills\openai-pptx\scripts\campaign_storyboard_pptx_builder.py" --self-test` |
| **46** | `openai-excel-live` | **Core** | Kết nối và điều khiển trực tiếp sổ làm việc Microsoft Excel đang mở trên màn hình thông qua add-in/phiên kết nối mà không làm mất trạng thái người dùng đang thao tác. | `& $py -X utf8 $router --recommend "openai-excel-live"` |
| **47** | `openai-template-creator` | **Core** | Đóng gói bất kỳ tài liệu, slide, bảng tính, email hay hình ảnh tham chiếu nào thành một skill mẫu tái sử dụng lâu dài với `preview.png` và đúng nhận diện thương hiệu gốc. | `& $py -X utf8 $router --recommend "openai-template-creator"` |

---

## 4. Bảng Tổng Hợp 17 Công Cụ Python V7 Mới & Toàn Bộ Script Kiểm Định

Toàn bộ **29 script có `--self-test`** (17 script V7 mới + 12 script V6/V7 nền tảng) đều được chạy kiểm chứng tự động chỉ bằng **1 lệnh duy nhất**:

```powershell
& 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe' -X utf8 'C:\AI\full studio\.agents\skills\studio_skill_router.py' --self-test
```

### 17 Công Cụ V7 Mới Nhất

| Kỹ năng | Đường dẫn script (dưới `.agents/skills/`) | Chức năng chính |
| --- | --- | --- |
| `htpm-k6-master-producer` | `htpm-k6-master-producer/scripts/htpm_sku_and_delivery_guard.py` | Ánh xạ SKU → `SP_*_CUTOUT.png`, chuẩn hóa tên `YYMMDD HTPM ... final.mp4`, kiểm thư mục phẳng |
| `voice-studio-omnivoice-master` | `voice-studio-omnivoice-master/scripts/vo_24fps_grid_and_de_repeat.py` | Cắt lặp `1..5-gram` Whisper (`25ms` micro-fade), lượng tử hóa câu thoại lên lưới `24fps` (`0.25s`) |
| `dao-ly-storytelling-vf` | `dao-ly-storytelling-vf/scripts/dao_ly_shot_cadence_planner.py` | Lập EDL `T → Tr → C → Tr → T`, chống jump-cut, đo `non-speech RMS`, khóa 5 Vùng Đen Cấm `9:16` |
| `multi-platform-publish-matrix` | `multi-platform-publish-matrix/scripts/platform_delivery_validator.py` | Kiểm định gói xuất bản đa kênh, vân tay `.qc_pass.json`, `Ngang\`, `-14/-11 LUFS` & sinh Caption SEO |
| `remotion-best-practices` | `remotion-best-practices/scripts/remotion_safezone_scaffold.py` | Sinh component `.tsx` Remotion `9:16` khóa 5 vùng cấm + `Blur-Focus`, `Drop-Bounce`, `5-stop Gradient` |
| `remotion-captions` | `remotion-captions/scripts/remotion_word_glow_builder.py` | Sinh phụ đề từng từ phát sáng giữ màu chuẩn Face-Safe & Box-Safe trong vùng an toàn `9:16` |
| `ps` | `ps/scripts/ps_mcp_recipe_generator.py` | Sinh JSON payload cho Photoshop MCP (`select-and-harmonize`, `commercial-poster-4layer`, `eye-safe-retouch`) |
| `figma` | `figma/scripts/figma_tokens_to_brandkit.py` | Chuyển Figma Tokens sang `brand_guidelines.json` + `brand-tokens.css` (`5-stop Silk/Gold Gradient` + WCAG) |
| `hyperframes-registry` | `hyperframes-registry/scripts/offline_pack_finder.py` | Tìm Top-N trong kho 448 hiệu ứng FCP/Three.js/Liquid Glass offline bằng tiếng Việt & Anh |
| `slideshow` | `slideshow/scripts/agency_pitch_deck_builder.py` | Xuất Pitch Deck HTML5 standalone 0 phụ thuộc, có video player và ngăn kéo Speaker Notes (`S`) |
| `openai-xlsx` | `openai-xlsx/scripts/studio_kpi_financial_sheet.py` | Xuất bảng tính KPI 4 sheet Ads/ROAS/SKU/Lịch Video 100% công thức Excel động VNĐ |
| `openai-pdf` | `openai-pdf/scripts/qc_certificate_pdf_exporter.py` | Xuất Biên Bản Nghiệm Thu Chất Lượng Video A4 `.pdf` từ `.qc_pass.json` (3 tầng fallback 100% hợp lệ) |
| `openai-docx` | `openai-docx/scripts/client_contract_and_script_docx.py` | Xuất Word `.docx` Kịch bản Quay Dựng 3 Cột + Đề xuất Báo giá / Hợp đồng tiếng Việt có dấu |
| `openai-pptx` | `openai-pptx/scripts/campaign_storyboard_pptx_builder.py` | Xuất PowerPoint `.pptx` Cover, Hook 3 Tầng, Storyboard Phân cảnh TVC & KPI Dự kiến |
| `hyperframes-cli` | `hyperframes-cli/scripts/hyperframes_render_preflight.py` | Kiểm tra trước khi render HyperFrames: FPS/duration, font `fonts_tvc_vi`, asset lỗi, safe-zone & dung lượng |
| `remotion-to-hyperframes` | `remotion-to-hyperframes/scripts/tsx_to_hf_mapper.py` | Ánh xạ tự động `.tsx` Remotion (`AbsoluteFill`, `Sequence`, `spring`, `Audio`) sang HTML/GSAP HyperFrames |
| `style-sampling` | `style-sampling/scripts/episode_dna_cloner.py` | Nhân bản DNA nhịp cắt, camera, 5 màu HEX và Micro-SFX từ `reverse_blueprint.json` sang tập phim mới |

*(Cộng với bản nâng cấp V7 của `video-qc-auditor/scripts/forensic_qc_analyzer.py` hỗ trợ `--batch-dir` quét hàng loạt 5–10 video Final cùng lúc và kiểm chuẩn tên `<YYMMDD> <Brand> ... final.mp4`.)*

---

## 5. Quy Chuẩn Chung Bắt Buộc Trước Khi Bàn Giao Video Dọc `9:16`

Áp dụng thống nhất trên toàn bộ **47 Siêu Kỹ Năng V7** (`1080×1920`, đối chiếu `edit\canvas-tools\safe_zone_9x16.py`):

1. **5 Vùng Đen Cấm Tuyệt Đối (0px chữ, phụ đề, logo, sticker hay thẻ UI được chạm vào)**:
   - **Đỉnh**: `Y = 0 .. 248 px` (`Y >= 250 px`, CapCut `Y <= +0.74`).
   - **Đáy**: `Y = 1548 .. 1920 px` (`Y <= 1545 px`, CapCut `Y >= -0.61`).
   - **Lề trái**: `X = 0 .. 52 px` (`X >= 54 px`).
   - **Lề phải nửa trên (`Y < 860 px`)**: `X = 1026 .. 1080 px` (`X <= 1024 px`).
   - **Cột nút tương tác Phải–Dưới (`860 <= Y <= 1548 px`)**: `X = 886 .. 1080 px` (`X <= 884 px` — nếu căn giữa tối đa `680 px`, hoặc dịch tâm `X = 469 px` để dùng trọn `830 px`).
2. **Đặt tên & định tuyến xuất bản chuẩn**: `<YYMMDD> <Thương hiệu> <tên tiếng Việt có dấu> final.mp4`; bản ngang `16:9` bắt buộc đặt vào duy nhất thư mục con `Ngang\`.
3. **Khóa nghiệm thu bắt buộc**: Chạy `video-qc-auditor` (`forensic_qc_analyzer.py` + `video_qc_gate.py inspect/sign`) và `multi-platform-publish-matrix` (`platform_delivery_validator.py`) trước khi xuất Biên bản PDF (`qc_certificate_pdf_exporter.py`) và bàn giao khách hàng.
