---
name: multi-platform-publish-matrix
description: >-
  Kiểm định gói xuất bản và bàn giao video đa nền tảng chuẩn Full Studio V7 Tối Thượng
  cho TikTok, Facebook Reels, YouTube Shorts, YouTube 16:9 (Ngang\) và Màn hình TV
  Showroom. Kích hoạt trước khi đăng bài hoặc bàn giao khách để rà soát 100% quy chuẩn
  đặt tên (<YYMMDD> <Thương hiệu> <tên tiếng Việt có dấu> final.mp4), chứng nhận kiểm
  duyệt <file.mp4>.qc_pass.json khớp dấu vân tay SHA-256, ngưỡng âm lượng (-14.0 LUFS
  hữu cơ / -11.0 LUFS Reels Ads chuyển đổi), phân luồng bản ngang vào Ngang\, 5 Vùng
  Đen Cấm 9:16 và sinh bộ Caption + Hashtags chuẩn SEO từng kênh.
---

# Ma Trận Kiểm Định Xuất Bản Đa Nền Tảng V7 Tối Thượng (`multi-platform-publish-matrix`)

Skill thứ 47 là **cổng kiểm soát xuất bản cuối cùng (Pre-Publish & Handover Gate)** đặt ngay sau bước nghiệm thu kỹ thuật của [`video-qc-auditor`](../video-qc-auditor/SKILL.md) và định tuyến bàn giao của `edit/canvas-tools/final_delivery.py`. Mọi gói video thành phẩm trước khi đăng lên mạng xã hội, nạp USB màn hình TV showroom hoặc bàn giao khách hàng đều phải đi qua ma trận thông số và công cụ kiểm định tự động tại đây.

---

## 1. Ma Trận Thông Số Kỹ Thuật Chuẩn 5 Kênh Xuất Bản

| Hạng mục | TikTok (`9:16`) | Facebook Reels (`9:16`) | YouTube Shorts (`9:16`) | YouTube `16:9` (`Ngang\`) | Màn hình TV Showroom (`Ngang\`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tỷ lệ & Khung hình** | `9:16` · `1080×1920` (hoặc `2160×3840`) | `9:16` · `1080×1920` | `9:16` · `1080×1920` | `16:9` · `1920×1080` hoặc `3840×2160` | `16:9` · `1920×1080` (Full HD chuẩn TV) |
| **Tốc độ khung hình** | `30fps` (hoặc `60fps` đồng nhất nguồn) | `30fps` (hoặc `60fps` Ads chuyển động nhanh) | `30fps` / `60fps` | `24fps` (TVC) hoặc `30fps` | `30fps` hằng định (CFR, không VFR) |
| **Codec & Hệ màu** | H.264 High (`h264_nvenc`), `bt709` SDR, AAC `48kHz` | H.264 High (`h264_nvenc`), `bt709` SDR, AAC `48kHz` | H.264 High, `bt709` SDR, AAC `48kHz` | H.264 High (`12–20 Mbps`), `bt709` SDR, AAC `48kHz` | H.264 High **Level ≤ 4.2** (`10–15 Mbps`), `bt709` SDR, AAC `192kbps` tương thích USB/Smart TV |
| **Âm lượng mục tiêu (LUFS)** | **Hữu cơ:** `-14.0 LUFS` (`±1.0`)<br>**Ads:** `-11.0 LUFS` (`±0.8`) | **Hữu cơ:** `-14.0 LUFS` (`±1.0`)<br>**Reels Ads chuyển đổi:** **`-11.0 LUFS`** (`-11.5 .. -10.5`) | **`-14.0 LUFS`** (`-15.0 .. -13.0`) | **`-14.0 LUFS`** (`-15.0 .. -13.0`) | **`-14.0 LUFS`** (`-15.0 .. -13.0`) đều giữa các clip lặp vòng |
| **True Peak tối đa** | `≤ -1.0 dBTP` (hữu cơ) · `≤ -0.8 dBTP` (Ads) | `≤ -1.0 dBTP` (hữu cơ) · **`≤ -0.8 dBTP`** (Reels Ads) | `≤ -1.0 dBTP` | `≤ -1.0 dBTP` | `≤ -1.0 dBTP` (tránh rè loa TV cửa hàng) |
| **Thời lượng tối ưu** | `15s – 90s` (tối đa `180s`) | Ads chuyển đổi: `32s – 54s` · Chi tiết gói: `56s – 80s` (tối đa `90s` Reels) | Cốt lõi `≤ 60s` (hỗ trợ tối đa `180s`) | `90s – 15 phút` (TVC/Podcast/Recap) | `2 – 6 phút` lặp vòng liền mạch |
| **Thư mục định tuyến** | Thư mục gốc ngày/kênh (ngoài `Ngang\`) | Thư mục gốc ngày/kênh (ngoài `Ngang\`) | Thư mục gốc ngày/kênh (ngoài `Ngang\`) | **Bắt buộc trong thư mục con `Ngang\`** | **Bắt buộc trong thư mục con `Ngang\`** |
| **Vùng an toàn & Chữ** | Khóa cứng **5 Vùng Đen Cấm `9:16`** (`safe_zone_9x16.py`) | Khóa cứng **5 Vùng Đen Cấm `9:16`** (`safe_zone_9x16.py`) | Khóa cứng **5 Vùng Đen Cấm `9:16`** (`safe_zone_9x16.py`) | Tiêu đề an toàn cách mép `≥ 5%` | Phụ đề TV **`≥ 43px`** IN HOA đọc rõ từ `3–5m`, `0%` letterbox/pillarbox |
| **Chuẩn SEO đăng bài** | Hook 2 dòng đầu `≤ 80` ký tự + `4–5` hashtags ngách | Hook lợi ích/nỗi đau + CTA nhắn tin/hotline + `4–6` hashtags | Tiêu đề `≤ 100` ký tự kèm `#Shorts` + `3–5` hashtags | Tiêu đề `≤ 70` ký tự + mô tả có mốc thời gian + `5–8` hashtags | Nhãn playlist USB gọn, đồng nhất âm lượng, không đen đầu/cuối |

### Nhắc nhanh 5 Vùng Đen Cấm Video Dọc `9:16` (`1080×1920`)

Đối chiếu trực tiếp `edit/canvas-tools/safe_zone_9x16.py` — `0 pixel` chữ, phụ đề, logo, hộp giá, thẻ UI hay PiP được phép chạm vào:

1. **Trên đỉnh:** `Y = 0 .. 248 px` (vùng trắng bắt đầu từ `Y ≥ 250 px`, CapCut `Y ≤ +0.74`).
2. **Dưới đáy:** `Y = 1548 .. 1920 px` (vùng trắng kết thúc tại `Y ≤ 1545 px`, CapCut `Y ≥ -0.61`).
3. **Lề trái:** `X = 0 .. 52 px` (vùng trắng bắt đầu từ `X ≥ 54 px`).
4. **Lề phải nửa trên (`Y < 860 px`):** `X = 1026 .. 1080 px` (giữ `X ≤ 1024 px`).
5. **Cột nút tương tác Phải-Dưới (`Y = 860 .. 1548 px`):** `X = 886 .. 1080 px` — ở nửa dưới khung hình (`Y ≥ 860 px`), mọi phụ đề/hộp chữ/thẻ Bento phải nằm trọn trong `X = [54 .. 884 px]`.

---

## 2. Quy Chuẩn Bắt Buộc Về Đặt Tên, Phân Luồng Thư Mục & Chứng Nhận QC

### A. Quy tắc Đặt Tên Tệp Final (`100%` bắt buộc)

Mọi tệp `.mp4` trong gói xuất bản phải tuân thủ chính xác mẫu sau (khớp `edit/canvas-tools/final_delivery.py`):

```text
<YYMMDD> <Thương hiệu> <tên nội dung tiếng Việt có dấu> final.mp4
```

- **Ví dụ hợp lệ:**
  - `261128 HTPM 5 sản phẩm tuổi 25 final.mp4`
  - `261128 Việt Hàn tầm soát sức khỏe tổng quát miễn phí final.mp4`
  - `Ngang\261128 HTPM hành trình chăm sóc sức khỏe phụ nữ final.mp4`
- **Các lỗi bị chặn ngay (`FAIL`):**
  - Dùng dấu gạch dưới nối từ hoặc hậu tố in hoa kiểu `_FINAL.mp4` (`HTPM_5_SAN_PHAM_FINAL.mp4`).
  - Thiếu tiền tố ngày `YYMMDD` 6 chữ số hợp lệ hoặc viết sai ngày (ví dụ `261345`).
  - Sai mã `<Thương hiệu>` chuẩn (`HTPM`, `AVPM`, `BOJOMI`, `K4`, `K5`, `F20`, `Feel Chicken`, `MS Nội Thất`, `Việt Hàn`, `Thiện Trang`, hoặc tên thương hiệu truyền qua `--brand`).
  - Viết phần tên nội dung hoàn toàn không dấu tiếng Việt hoặc `IN HOA TOÀN BỘ`.
  - Hậu tố không đúng ` final.mp4` (chữ thường, 1 dấu cách trước `final.mp4`, đuôi `.mp4` chữ thường).

### B. Quy tắc Phân Luồng Thư Mục Ngang/Dọc

- **Video Ngang (`16:9`, `width > height`):** **Bắt buộc** đặt trong thư mục con `Ngang\` (đúng chính tả hoa-thường `Ngang`). Đặt bản `16:9` ngoài gốc bị báo lỗi `HORIZONTAL_OUTSIDE_NGANG_DIR`.
- **Video Dọc (`9:16`, `height > width`):** Đặt trực tiếp tại thư mục gốc của ngày/chiến dịch, **cấm** bỏ nhầm vào `Ngang\` (`VERTICAL_INSIDE_NGANG_DIR`).
- **Quy tắc thư mục phẳng của `HTPM`:** Chỉ nhóm theo thư mục ngày `<YYMMDD - Ngày DD.MM.YYYY>\` và thư mục con `Ngang\` (nếu có bản ngang). Không tạo thư mục con riêng cho từng video lẻ.

### C. Quy tắc Chứng Nhận Kiểm Duyệt `.qc_pass.json`

- Mỗi tệp `<ten_file>.mp4` **bắt buộc** đi kèm tệp chứng nhận `<ten_file>.mp4.qc_pass.json` nằm liền kề trong cùng thư mục (tạo bởi `edit/canvas-tools/video_qc_gate.py sign` và đồng bộ qua `copy-cert`).
- Trạng thái bắt buộc: `"verdict": "PASS"` và `"auditor_verified": true`.
- **Khóa vân tay chống tráo tệp (Forensic Fingerprint):** Công cụ tự tính lại `file_size` và `sha256_head_tail` (64 KB đầu + 64 KB cuối tệp `.mp4`) đối chiếu với `.qc_pass.json`. Nếu tệp `.mp4` bị render đè hoặc chỉnh sửa sau khi ký QC, cổng xuất bản chặn ngay (`QC_FINGERPRINT_HASH_MISMATCH`).
- **Đối chiếu ngưỡng LUFS:** Đọc `integrated_lufs` trong `.qc_pass.json` (hoặc `.qc_audit.json` nếu có) để xác nhận khớp mục tiêu `-14.0 LUFS` (hữu cơ / `16:9` / TV) hoặc `-11.0 LUFS` (Reels Ads chuyển đổi).

---

## 3. Công Cụ Tự Động V7 — `platform_delivery_validator.py`

Sử dụng [`.agents/skills/multi-platform-publish-matrix/scripts/platform_delivery_validator.py`](./scripts/platform_delivery_validator.py) chạy bằng **Python 3.11 (`-X utf8`)**. Script tự động tận dụng `ffprobe` (nếu có trên `PATH`) để đọc kích thước, xoay hiển thị, FPS, thời lượng và codec thực của từng `.mp4`, đồng thời hoạt động độc lập chỉ với thư viện chuẩn Python 3.11.

### Lệnh Chạy Thực Tế (PowerShell)

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$validator = 'C:\AI\full studio\.agents\skills\multi-platform-publish-matrix\scripts\platform_delivery_validator.py'

# 1. Tự kiểm định toàn bộ bộ công cụ (phải in SELF_TEST_OK)
& $py -X utf8 $validator --self-test

# 2. Quét thư mục thành phẩm, kiểm tra 100% quy chuẩn & xuất bộ Caption + Hashtags SEO
& $py -X utf8 $validator `
  --dir 'D:\XUẤT CAPCUT\hằng thu pharma\261128 - Ngày 28.11.2026' `
  --brand 'HTPM' `
  --generate-captions `
  --out-json 'D:\XUẤT CAPCUT\hằng thu pharma\261128 - Ngày 28.11.2026\publish_matrix_report.json'

# 3. Kiểm định gói Reels Ads chuyển đổi (khóa ngưỡng -11.0 LUFS) cho Việt Hàn / Thiện Trang
& $py -X utf8 $validator `
  --dir 'Z:\Máy tính khác\My Computer\Việt Hàn - Thiện Trang\VIỆT HÀN\File Hoàn Thiện Việt Hàn' `
  --brand 'Việt Hàn' `
  --mode ads `
  --generate-captions `
  --out-json '.\publish_viethan_ads_report.json'
```

### Danh Sách Tham Số CLI

| Tham số | Vai trò |
| :--- | :--- |
| `--dir <đường dẫn>` | Thư mục thành phẩm cần quét đệ quy toàn bộ tệp `.mp4` (bao gồm cả thư mục con `Ngang\`). |
| `--brand <mã/tên>` | Mã hoặc tên thương hiệu kỳ vọng (hỗ trợ chuẩn hóa tự động `htpm` → `HTPM`, `avpm` → `AVPM`, `viethan` → `Việt Hàn`, `thientrang` → `Thiện Trang`, `feelchicken` → `Feel Chicken`, `ms_noithat` → `MS Nội Thất`, `f20` → `F20`, hoặc thương hiệu tùy chỉnh). |
| `--mode <auto\|organic\|ads>` | Chế độ đối chiếu LUFS: `organic` (`-14.0 LUFS`), `ads` (`-11.0 LUFS` cho bản dọc Reels Ads), hoặc `auto` (mặc định: tự nhận diện Ads theo thương hiệu/từ khóa bán hàng trong tiêu đề, còn lại áp `-14.0 LUFS`). |
| `--generate-captions` | Tự động sinh bộ **Caption + Hashtags + Tags chuẩn SEO** cho từng nền tảng phù hợp với hướng khung hình (bản dọc: **TikTok, Facebook Reels, YouTube Shorts**; bản ngang `Ngang\`: **YouTube 16:9, TV Showroom**). |
| `--out-json <tệp.json>` | Ghi toàn bộ báo cáo kiểm định chi tiết, ma trận sẵn sàng từng kênh và bộ caption SEO ra tệp JSON UTF-8. |
| `--captions-md <tệp.md>` | *(Tùy chọn)* Xuất thêm bảng Caption & Hashtags định dạng Markdown sẵn sàng copy đăng bài. |
| `--self-test` | Chạy bộ kiểm thử tự động 10 kịch bản (đạt chuẩn + vi phạm đặt tên `_FINAL`, thiếu/lỗi `.qc_pass.json`, lệch vân tay SHA-256, đặt bản ngang sai thư mục, đặt bản dọc nhầm vào `Ngang\`, lệch LUFS) trong thư mục tạm và in `SELF_TEST_OK`. |

### Mã Thoát (Exit Codes)

- `0`: Toàn bộ `.mp4` trong `--dir` đạt `PASS` (`100%` sạch lỗi).
- `2`: Có ít nhất 1 tệp `.mp4` không đạt (`FAIL`) hoặc thư mục không chứa tệp `.mp4` nào — đọc chi tiết `errors` trong tệp `--out-json` để khắc phục trước khi đăng/bàn giao.

---

## 4. Luồng Phối Hợp Chuẩn Trước Khi Bàn Giao Khách

1. **Nghiệm thu Forensic & Ký QC:** Chạy [`video-qc-auditor`](../video-qc-auditor/SKILL.md) (`video_qc_gate.py inspect` + `sign`) để sinh `<final.mp4>.qc_pass.json`.
2. **Định tuyến 3 Đích & Tách `Ngang\`:** Chạy `edit/canvas-tools/final_delivery.py` kèm `video_qc_gate.py copy-cert` để đồng bộ cặp `.mp4` + `.qc_pass.json` sang thư mục khách hàng, `04_Videos_Final` và `D:\XUẤT CAPCUT`.
3. **Kiểm định Xuất Bản Đa Nền Tảng (Skill này):** Chạy `platform_delivery_validator.py --dir ... --brand ... --generate-captions --out-json ...` xác nhận `100% PASS` và lấy bộ Caption + Hashtags SEO từng kênh.
4. **Đóng gói Hồ sơ Khách & Mở Vị Trí Tệp:** Nếu cần xuất bộ kế hoạch/biên bản chiến dịch, chuyển tiếp sang [`agency-client-deliverables`](../agency-client-deliverables/SKILL.md); khi bàn giao file cuối cho người dùng, gọi MCP `show_file_location_card` trỏ thẳng tới tệp trong thư mục nhãn hàng.
