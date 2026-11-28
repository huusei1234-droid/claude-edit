---
name: htpm-k6-master-producer
description: >-
  Bộ kỹ năng V7 Tối Thượng chuyên sản xuất Video và Thiết kế cho Hằng Thu
  Pharma (HTPM — K6 & K4): khóa cứng 100% ảnh sản phẩm thật SP_*_CUTOUT.png
  cho từng SKU (0% hộp trắng giả), tạo ảnh trong Dự án HTPM trên ChatGPT Plus
  kèm tự xóa chat tạm, xoay vòng 100% dàn Gemini Web Pro u/0..u/9 trước khi
  sang Google Flow/Muse, đặt tên chuẩn `<YYMMDD> HTPM <tên tiếng Việt có dấu>
  final.mp4`, lưu phẳng theo ngày (bản 16:9 vào `Ngang\`, cấm thư mục con
  bài lẻ) và nghiệm thu bằng `htpm_sku_and_delivery_guard.py` + `video-qc-auditor`.
---

# HTPM K6 & K4 Master Producer (Chuẩn V7 Tối Thượng)

Áp dụng bắt buộc cho mọi lượt sản xuất video, TVC, Reels tư vấn (`K6 - Hằng Thu Pharma`), phim ngắn (`K4 - Mẹ Chồng Nàng Dâu`) và poster/thiết kế của **Hằng Thu Pharma (`HTPM`)**.

---

## 1. Bảng Khóa Cứng 100% Ảnh Sản Phẩm Thật (`SP_*_CUTOUT.png`)

Kho ảnh cutout chuẩn: `C:\AI\full studio\output\batch-htav-261125\product_cutouts\`
Kho Brand Kit & mẫu đại sứ: `C:\AI\full studio\BO_KIEN_THUC_TVC_AI_PORTABLE\03_TAI_NGUYEN_DUNG_CHUNG\brand_kits\01_HTPM_Hang_Thu_Pharma\`
- Logo chính thức: `ht_logo_official.png`
- Mẫu đại sứ chuẩn: `ambassadors_models\MAU_CHI_HANG_PORTRAIT.png`, `ambassadors_models\MAU_DAI_SU_BLAZER_CAMEL.jpg`
- Thông số nhận diện (`brand_guidelines.json`): bảng màu `#C91860` / `#FFD6E5` / `#F6CF65` / `#0B7A53`, gradient `rose_silk`, font `Fraunces-Black` / `BeVietnamPro-SemiBold` / `DancingScript-Bold`, LUT `01_HTPM_Beauty_Rosy_Skin.cube`, giọng clone `THANH THANH TVC (78ef243f)`.
- Câu miễn trừ chuẩn cho thực phẩm bảo vệ sức khỏe (khi đề bài yêu cầu): *"Thực phẩm này không phải là thuốc và không có tác dụng thay thế thuốc chữa bệnh."*

| SKU Hằng Thu Pharma | Từ khóa nhận diện trong kịch bản | File `SP_*_CUTOUT.png` khóa cứng (Đơn / Chính) | File thay thế / Combo cùng kho |
| :--- | :--- | :--- | :--- |
| **Ngọc Long Hoàn** | `ngọc long hoàn`, `ngọc long`, `nlh` | `SP_NGOC_LONG_HOAN_CUTOUT.png` | — |
| **Viên Đặt Phụ Khoa Hộp Xanh** | `hộp xanh`, `phụ khoa hộp xanh`, `viên đặt` *(không phải LT Plus)* | `SP_VIEN_DAT_HOP_XANH_CUTOUT.png` | `SP_HOP_XANH_CUTOUT.png` *(trùng mã SHA-256)* |
| **Viên Dưỡng Romance Love** | `romance love`, `viên dưỡng romance`, `romance` *(không kèm VIP/DDVS)* | `SP_ROMANCE_LOVE_CUTOUT.png` | — |
| **Viên Dưỡng / DDVS Romance VIP** | `romance vip`, `vip romance`, `ddvs romance`, `dung dịch vệ sinh romance` | `SP_ROMANCE_VIP_CUTOUT.png` | — |
| **Gel Phụ Khang Hằng Thu** | `gel phụ khang`, `phụ khang` | `SP_GEL_PHU_KHANG_CUTOUT.png` | Combo: `SP_GEL_PHU_KHANG_COMBO_CUTOUT.png` |
| **Điều Kinh HT** | `điều kinh`, `điều kinh ht`, `điều kinh bổ trứng` | `SP_DIEU_KINH_HT_CUTOUT.png` | Đơn khác: `SP_DIEU_KINH_CUTOUT.png` · Combo: `SP_DIEU_KINH_COMBO_CUTOUT.png` |
| **Dạ Dày HT** | `dạ dày` *(có dấu)*, `da day ht`, `da day hang thu` | `SP_DA_DAY_HT_BOX_CUTOUT.png` | Viên: `SP_DA_DAY_HT_PILLS_CUTOUT.png` · Combo: `SP_DA_DAY_HT_COMBO_CUTOUT.png` |
| **LT Plus** | `lt plus`, `lt+`, `viên đặt phụ khoa lt plus` | `SP_LT_PLUS_CUTOUT.png` | Combo: `SP_LT_PLUS_COMBO_CUTOUT.png` |
| **Legend WhiteSkin** *(nhóm cùng kho)* | `white skin`, `whiteskin` | `SP_WHITESKIN_COMBO_CUTOUT.png` | — |

### Luật Thép Chống Hộp Trắng Giả & Nhầm SKU
1. **0% hộp trắng giả / bao bì AI tự vẽ**: Mọi cảnh quay AI hoặc poster có sự xuất hiện của hộp, vỉ, chai, tuýp sản phẩm **BẮT BUỘC** gắn đúng file `SP_*_CUTOUT.png` của SKU đó vào `refs` (chế độ `Thành phần` / `ingredients`) hoặc ghép đè ảnh PNG thật ở hậu kỳ.
2. **Chống nhầm chéo SKU**:
   - Không để `Viên đặt phụ khoa LT Plus` lấy nhầm `SP_VIEN_DAT_HOP_XANH_CUTOUT.png`.
   - Không để cụm `da dày` (da mặt dày) khớp nhầm sang `Dạ Dày HT`.
   - Không để ảnh sản phẩm An Vượng (`av01_protein_*`, `av02_bojomi_*`, `av03_collamela_*`, `av04_curcumilk_*`) lọt vào video của SKU Hằng Thu Pharma.
3. **Trước khi dựng hoặc sinh hình**: Chạy `htpm_sku_and_delivery_guard.py --match-sku` (hoặc `--script-file`) để lấy danh sách chính xác đường dẫn `SP_*_CUTOUT.png` theo đúng thứ tự xuất hiện trong kịch bản.

---

## 2. Quy Trình Tạo Ảnh & Video AI Chuẩn HTPM (Brave `:9333`)

### A. Tạo Ảnh Tham Chiếu & Minh Họa (Dự án `HTPM` trên ChatGPT Plus → Tự Xóa Chat Tạm)
1. Chuỗi dự phòng 4 tầng (`edit\canvas-tools\ai_ref_video.py`):
   - **Tầng 1 (Mặc định ưu tiên)**: **ChatGPT Plus** (`chatgpt::chatgpt-image`, `canvas\desktop\chatgpt-driver.js`).
   - **Tầng 2**: **Gemini 2.1** (`flow::flow-nano-banana-2-1`).
   - **Tầng 3**: **Google Flow** (`flow::flow-nano-banana-pro`).
   - **Tầng 4**: **Muse** (`muse::muse-image`).
2. **Bắt buộc chạy trong Dự án `HTPM`**:
   - Driver `chatgpt-driver.js` mở đúng Dự án `HTPM` (`g-p-6b093335deb88191accc76e34088233f`, URL `https://chatgpt.com/g/g-p-6b093335deb88191accc76e34088233f/project`), chạy song song tối đa 3 Tab cùng lúc trên cửa sổ Brave `:9333`.
   - **Tự xóa làm sạch bộ nhớ**: Ngay sau khi tải ảnh xong ở mỗi Tab, giữ mặc định tự động gọi `cleanupConversationAfterDownload()` → `window.__chatgptUi.deleteCurrentConversation()` (không bật `keepChat: true`) để không làm rác lịch sử Dự án `HTPM`.

### B. Tạo Video AI (`Gemini Web Pro u/0..u/9 → Google Flow → Sora Plus → Muse`)
1. **Ưu tiên số 1 — Gemini Web Pro trên Brave (`:9333`)** (`canvas\desktop\gemini-driver.js`, `gemini::gemini-video`):
   - Đặt đúng thời lượng **`10s`** (`10 giây`) hoặc **`15s`** (`15 giây`) và đúng tỷ lệ khung (`9:16` hoặc `16:9`), luôn đính kèm ảnh tham chiếu nhân vật và/hoặc `SP_*_CUTOUT.png`.
   - Hệ thống **tự động quét và xoay vòng cạn 100% dàn tài khoản Google Pro đã đăng nhập trong Brave từ `u/0` đến `u/9`** (`MAX_SCAN_NICKS = 10`). Nick nào chạm giới hạn ngày được đánh dấu nghỉ `6 giờ` và chuyển ngay sang nick kế tiếp.
2. **Chỉ chuyển sang Google Flow khi đã cạn sạch toàn bộ acc Gemini Web Pro (`u/0..u/9`)**:
   - Dùng `flow::flow-omni-1.2-flash` ở **chế độ `Thành phần`** (`videoMode: "reference"` / `ingredients`, không dùng `frames` khi cần khóa nhân vật + sản phẩm) và cân `seconds` vừa khít thời lượng cảnh cần dùng (`calc_optimal_flow_seconds`).
   - Nếu sản xuất cả bản dọc và bản ngang cho bài TVC/AI: tạo riêng **2 lượt độc lập** (`9:16` và `16:9`), không crop ép khung hình.
3. **Dự phòng cuối**: `Sora Plus` (`chatgpt::sora-video`) → `Muse` (`muse::muse-video`), vẫn bắt buộc truyền `refs`.

---

## 3. Quy Chuẩn Hậu Kỳ & Nghiệm Thu K6 / K4

1. **Dựng K6 (`K6 - Hằng Thu Pharma`)**:
   - Dạng chuyên gia Chị Hằng ngồi bàn tư vấn: tuân thủ `.agents\skills\talking-head-ngoi-ban\SKILL.md` (cắt sạch 100% thoại lặp bằng Whisper trước khi dựng, giữ nguyên khung hình mẫu 0px kéo lên/xuống, tách RVM đặt thẻ bài B-Roll & icon chủ đề phía sau vai mẫu, hộp Hook vàng 3s đầu, tắt phụ đề dưới khi chữ nhấn đỉnh đầu đang bật, 0% BGM và chuẩn âm lượng `-14.0 LUFS`).
   - Dạng TVC/bán hàng/animation sản phẩm: tuân thủ `talking-head-v3` hoặc `tvc-qc-san-pham`, luôn giữ `SP_*_CUTOUT.png` rõ nét nguyên bản nhãn mác.
2. **Dựng K4 (`K4 - Mẹ Chồng Nàng Dâu`)**:
   - Tuân thủ tính liên tục nhân vật, trang phục, đạo cụ, nhân quả hành động trước–sau, tỷ lệ cảnh Toàn (`WS/MLS`) đạt `25%–35%` tổng số shot.
3. **Kiểm Vùng An Toàn Dọc `1080×1920`**:
   - Mọi bản dọc có chữ/phụ đề/UI overlay kiểm theo `edit\canvas-tools\safe_zone_9x16.py`:
     - Tránh 5 vùng cấm (`Y < 250`, `Y ≥ 1545`, `X < 54`, `X ≥ 1024` khi `Y < 860`, và `X ≥ 884` khi `860 ≤ Y < 1545`).
4. **Nghiệm Thu QC Độc Lập**:
   - Chạy trọn 6 bước của `.agents\skills\video-qc-auditor\SKILL.md` (`forensic_qc_analyzer.py` + `video_qc_gate.py inspect` + subagent `video-qc-auditor` soi bảng ảnh cắt + ký `sign --verdict PASS` tạo `<final.mp4>.qc_pass.json`).

---

## 4. Quy Tắc Đặt Tên & Lưu Phẳng Bắt Buộc (Cấm Thư Mục Con Bài Lẻ)

1. **Công thức đặt tên file Final mặc định**:
   ```text
   <YYMMDD> HTPM <tên tiếng Việt có dấu> final.mp4
   ```
   - Ví dụ đạt chuẩn: `261128 HTPM 5 sản phẩm tuổi 25 final.mp4`, `261128 HTPM Ngọc Long Hoàn 3 dấu hiệu chồng cạn pin final.mp4`.
   - **Cấm tuyệt đối**:
     - Tên gạch dưới hoặc IN HOA toàn bộ kiểu `HTPM_5_SAN_PHAM_FINAL.mp4`, `261128 HTPM NGỌC LONG HOÀN final.mp4`.
     - Thiếu `YYMMDD`, thiếu chữ `HTPM` (hoặc bị cắt mất chữ thành `261127 ệ thống...`), hoặc thiếu `final.mp4`.
     - Cho phép giữ viết hoa các mã quy ước ngắn: `HT`, `HTPM`, `LT`, `VIP`, `K6`, `K4`, `TVC`, `AI`, `QC`, `USP`, `KOL`.

2. **Quy tắc lưu phẳng vào thư mục ngày (`0%` thư mục con cho bài lẻ)**:
   - **Bản dọc (`9:16`) — Lưu phẳng trực tiếp vào thư mục ngày**:
     - `...\05. Video Hoàn Thiện\K6 - Hằng Thu Pharma\<YYMMDD - Ngày DD.MM.YYYY>\<YYMMDD> HTPM <tên tiếng Việt có dấu> final.mp4`
     - Đường dẫn thực trên Google Drive (tùy máy ánh xạ `G:\` hoặc `Z:\`):
       - `G:\.shortcut-targets-by-id\1qjnlz_54ZT5OlI9dKMelZ5PJauD4etj-\hằng thu pharma\05. Video Hoàn Thiện\K6 - Hằng Thu Pharma\<YYMMDD - Ngày DD.MM.YYYY>\`
       - hoặc `Z:\.shortcut-targets-by-id\1qjnlz_54ZT5OlI9dKMelZ5PJauD4etj-\hằng thu pharma\05. Video Hoàn Thiện\K6 - Hằng Thu Pharma\<YYMMDD - Ngày DD.MM.YYYY>\`
       - hoặc `Z:\Máy tính khác\My Computer\hằng thu pharma\05. Video Hoàn Thiện\K6 - Hằng Thu Pharma\<YYMMDD - Ngày DD.MM.YYYY>\`
   - **Bản ngang (`16:9`) — Tự động vào duy nhất thư mục con `Ngang\`**:
     - `...<YYMMDD - Ngày DD.MM.YYYY>\Ngang\<YYMMDD> HTPM <tên tiếng Việt có dấu> final.mp4`
   - **CẤM TUYỆT ĐỐI** tạo thêm thư mục con cho từng bài/video lẻ bên trong thư mục ngày (như `<YYMMDD - Tên bài>\`, `01 - Ngọc Long Hoàn\`, `Video 1\`), và không tạo thêm thư mục con lồng bên trong `Ngang\`.
   - **Kênh K4**: Lưu vào `...\05. Video Hoàn Thiện\K4 - Mẹ Chồng Nàng Dâu\` (bản `16:9` đặt trong `Ngang\`).
   - **Bản sao lưu & trả thẻ mở tệp**: Sao lưu kèm chứng nhận `.qc_pass.json` sang `D:\XUẤT CAPCUT\hằng thu pharma\` và `04_Videos_Final\`, sau đó luôn trả nút 1 chạm qua MCP `show_file_location_card` (`open-folder_explorer`).

---

## 5. Công Cụ Kiểm Soát Tự Động (`htpm_sku_and_delivery_guard.py`)

Chạy bằng Python 3.11 chế độ UTF-8 (`-X utf8`) trước khi sinh ảnh/video và ngay trước khi bàn giao:

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$guard = 'C:\AI\full studio\.agents\skills\htpm-k6-master-producer\scripts\htpm_sku_and_delivery_guard.py'

# 1. Tự kiểm tra công cụ (bắt buộc in SELF_TEST_OK)
& $py -X utf8 $guard --self-test

# 2. Ánh xạ tên sản phẩm / kịch bản -> đường dẫn SP_*_CUTOUT.png chuẩn
& $py -X utf8 $guard --match-sku "Combo Điều Kinh HT, kèm Gel Phụ Khang và Romance VIP"
& $py -X utf8 $guard --script-file "D:\tam\kich_ban_k6.txt"

# 3. Sinh tên file & đường dẫn giao hàng chuẩn (9:16 phẳng / 16:9 vào Ngang\)
& $py -X utf8 $guard --format-name --date 261128 --title "5 sản phẩm tuổi 25"
& $py -X utf8 $guard --format-name --date 261128 --title "Ngọc Long Hoàn" --orientation 16:9

# 4. Kiểm tra thư mục ngày hoặc gốc kênh (bắt tên sai + thư mục con thừa)
& $py -X utf8 $guard --audit-folder "G:\.shortcut-targets-by-id\1qjnlz_54ZT5OlI9dKMelZ5PJauD4etj-\hằng thu pharma\05. Video Hoàn Thiện\K6 - Hằng Thu Pharma\261128 - Ngày 28.11.2026"
```

Mã thoát của guard:
- `0`: Đạt chuẩn 100%.
- `1`: Phát hiện lỗi (sai tên file, thiếu file cutout trên đĩa, hoặc có thư mục con thừa cho bài lẻ) — **dừng bàn giao và sửa ngay**.
- `2`: Không khớp SKU HTPM nào (chỉ áp dụng khi chạy `--match-sku`) hoặc sai tham số dòng lệnh.
