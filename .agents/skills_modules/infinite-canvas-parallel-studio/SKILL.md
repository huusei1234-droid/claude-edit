---
name: infinite-canvas-parallel-studio
description: >-
  Điều phối tạo ảnh & video AI song song qua Infinite Canvas (127.0.0.1:17371)
  và Brave CDP (:9333) chuẩn V9: 2–5 tab nền createBackgroundPage (0% cướp
  chuột), ảnh trong ChatGPT Plus Dự án HTPM (3 tab //, tự xóa chat tạm), video
  Gemini Web Pro u/0..u/9 trước rồi Google Flow chế độ Thành phần
  (capcutvid274 → hangndna, tối đa 3 @mention Ingredients, tách 9:16 và
  Ngang\16:9, dọn node sau khi xuất). Dùng khi cần sinh hàng loạt ảnh tham
  chiếu / clip AI cho TVC, Talking Head, HTPM, An Vượng, Việt Hàn.
---

# Infinite Canvas Parallel Studio — Skill V9 (#53)

> [!IMPORTANT]
> Skill này chuẩn hóa **luồng chạy song song** cho mọi tác vụ sinh ảnh & video
> AI qua **Infinite Canvas Agent `127.0.0.1:17371`** + **Brave CDP `:9333`**.
> Thứ tự tài khoản & quota chi tiết xem thêm skill `ai-video-account-rotator`;
> skill này lo phần **chia batch, mở tab nền, ràng buộc an toàn và manifest**.

---

## 1. Kiến Trúc Luồng

```
jobs.json ──► canvas_brave_batch_orchestrator.py (validate + chia hàng đợi)
                 │
                 ├─ mode=image ─► ChatGPT Plus · Dự án HTPM · 3 tab nền //
                 │                 └─ tải ảnh → deleteCurrentConversation
                 │                 └─ dự phòng: Gemini Image → Flow Nano Banana Pro → Muse
                 │
                 └─ mode=video ─► Gemini Web Pro u/0 → u/9 (cạn 100% trước)
                                   └─ hết lượt → Google Flow "Thành phần"
                                        capcutvid274@gmail.com → hangndna@gmail.com
                                        ≤ 3 @mention Ingredients / cảnh
                                        2 lượt riêng: 9:16 (gốc) + 16:9 (Ngang\)
                                   └─ dự phòng cuối: Muse (vẫn truyền referenceNodeIds)
                 ▼
          manifest.json (thực thi) ─► Canvas Agent :17371 ─► export ─► cleanup node
```

## 2. Quy Tắc Khóa Cứng (Hard Rules)

| # | Quy tắc | Giá trị |
|---|---|---|
| R1 | Tab song song tối đa | **`<= 5`** (mặc định `3`); ảnh ChatGPT HTPM cố định `3` |
| R2 | Mở tab | **Chỉ `createBackgroundPage`** (CDP `Target.createTarget` `background: true`) — cấm `bringToFront`, cấm focus cửa sổ, **0% cướp chuột/bàn phím** |
| R3 | Ingredients / cảnh | **`<= 3`** `@[node:<id>]` ở chế độ `videoMode: "reference"` (Thành phần) — cấm chế độ Khung hình |
| R4 | Chống hộp giả | Cảnh có sản phẩm (`has_product: true`) **bắt buộc** có `sku_ref` trỏ tới `SP_*_CUTOUT.png` thật; thiếu → job bị chặn `BLOCKED_NO_SKU_REF` |
| R5 | Định dạng video | Mỗi cảnh tạo **2 lượt độc lập**: `9:16` (1080×1920, thư mục gốc) + `16:9` (1920×1080, thư mục con `Ngang\`) |
| R6 | Thời lượng | `seconds` khớp thời lượng thực trên timeline (3–8s), không sinh dư |
| R7 | ChatGPT | 100% trong Dự án `HTPM` (`https://chatgpt.com/g/g-p-6b093335deb88191accc76e34088233f/project`), tải xong **xóa chat tạm** |
| R8 | Dọn canvas | Sau khi export ra đĩa gọi `cleanup_exported_canvas_nodes()` — bảng luôn sạch |
| R9 | Đĩa | File trung gian ở `C:\AI\full studio` / `d:\AI\full studio`; chỉ chép Master sang `Z:\` |

## 3. Hàng Đợi Tài Khoản

- **Image**: hàng `HTPM-tab1`, `HTPM-tab2`, `HTPM-tab3` (round-robin đều).
- **Video Gemini**: `gemini-u0 … gemini-u9` — chia đều (round-robin) theo số
  worker; mỗi worker giữ 1 tab nền, lần lượt cạn nick `u/N` rồi sang nick kế.
- **Video Flow fallback**: `flow-capcutvid274` → `flow-hangndna` (ưu tiên
  `capcutvid274` tới khi hết điểm).
- Mỗi job trong manifest được gắn `queue`, `worker`, `fallback_chain`.

## 4. Định Dạng `jobs.json`

```json
{
  "project": "261128 HTPM 5 san pham",
  "out_dir": "C:\\AI\\full studio\\scratch\\htpm_batch",
  "jobs": [
    {"id": "S01", "prompt": "Chị Hằng cầm hộp ... ", "seconds": 4,
     "has_product": true, "sku_ref": "SP_LTPLUS_CUTOUT.png",
     "ingredients": ["node_face", "node_sku", "node_room"]},
    {"id": "S02", "prompt": "Phòng tư vấn ánh sáng ấm", "seconds": 3}
  ]
}
```

## 5. Chạy Orchestrator

```powershell
$py = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
$s  = "C:\AI\full studio\.agents\skills\infinite-canvas-parallel-studio\scripts\canvas_brave_batch_orchestrator.py"
& $py -X utf8 $s --self-test
& $py -X utf8 $s --jobs-json jobs.json --mode video --workers 3 --out-manifest manifest.json
& $py -X utf8 $s --jobs-json jobs.json --mode image --workers 3 --out-manifest manifest_img.json
```

- Exit `0` = mọi job hợp lệ; exit `2` = có job bị chặn (xem `blocked` trong manifest);
  exit `1` = lỗi tham số/đầu vào.
- Manifest chỉ là **kế hoạch thực thi**; bước chạy thật dùng
  `d:\AI\full studio\edit\canvas-tools\ai_ref_video.py`
  (`generate_ref_images_parallel_batch(max_workers=3)`,
  `generate_videos_parallel_batch(max_workers<=4)`) đọc manifest.

## 6. Quy Trình 6 Bước

1. Bật Full Studio (Agent `:17371`, Brave `:9333`) nếu chưa chạy — kiểm tra `GET http://127.0.0.1:17371/health`.
2. Viết `jobs.json` (≤ 3 Ingredients/cảnh, `sku_ref` cho cảnh có sản phẩm).
3. Chạy orchestrator → `manifest.json`; sửa mọi job `blocked` trước khi chạy.
4. Tạo ảnh tham chiếu (mode `image`) → nạp node vào canvas → dùng id làm Ingredients.
5. Tạo video (mode `video`) theo manifest: Gemini `u/0..u/9` → Flow Thành phần; mỗi cảnh 2 lượt `9:16` + `16:9`.
6. Export ra đĩa → `cleanup_exported_canvas_nodes()` → QC (`video-qc-auditor`) → bàn giao.

## 7. Lỗi Thường Gặp

| Triệu chứng | Xử lý |
|---|---|
| Cửa sổ Brave bật lên giữa màn hình | Đang dùng `newPage()` thường → đổi sang `createBackgroundPage` |
| Flow từ chối > 3 Ingredients | Gộp asset (face+outfit) thành 1 ảnh tham chiếu |
| Hộp sản phẩm trống chữ / sai SKU | Thiếu `sku_ref` → orchestrator chặn; nạp `SP_*_CUTOUT.png` thật |
| Gemini báo hết lượt | Chuyển nick `u/N+1`; hết `u/9` → Flow `capcutvid274` → `hangndna` |
| Canvas đầy node | Gọi `cleanup_exported_canvas_nodes()` sau mỗi batch |

---

## Công Cụ V14 — Bác Sĩ Chẩn Đoán Brave CDP, Tự Xóa Chat Tạm HTPM & Dọn Sạch Node Canvas

- **Script V14**: [`scripts/canvas_node_janitor_and_cdp_doctor.py`](./scripts/canvas_node_janitor_and_cdp_doctor.py) — Python 3.11 thuần thư viện chuẩn (`UTF-8`), hoạt động ở **chế độ an toàn tuyệt đối (0% `taskkill` hay `Stop-Process` bất kỳ ứng dụng nào của người dùng)**.

### Tính Năng Cốt Lõi V14

1. **Dọn Sạch Node Infinite Canvas (`canvas_janitor`)**:
   - Đối chiếu đồ thị node & connections trên Canvas với `export_manifest.items` / `exported_node_ids` / metadata `exported` để phát hiện toàn bộ **orphaned exported nodes** (ảnh/video đã xuất ra đĩa nhưng chưa dọn), các node `error` và node helper (`config`/`text`) gắn kèm.
   - Bảo vệ tuyệt đối node đang chạy (`running`/`generating`/`queued`/`pending`), ảnh tham chiếu đang nuôi node chạy và **1 node gốc** (`export:folder` / `root_node_id` / `isRoot`) để bảng luôn gọn nhẹ đúng 1 node gốc, tránh nghẽn RAM.
   - Sinh sẵn các batch lệnh gọi `cleanup_exported_canvas_nodes([...])` (`ai_ref_video.py`) và payload HTTP `POST http://127.0.0.1:17371/api/tools` (`canvas_delete_nodes`).

2. **Kiểm Toán Phiên Chạy Song Song Brave CDP `:9333` (`brave_cdp_audit`, `chatgpt_htpm_audit`, `account_rotation_audit`)**:
   - **Tab nền 100% không cướp chuột**: xác minh toàn bộ tab tự động mở qua `createBackgroundPage` (`Target.createTarget` với `background: true`), bắt lỗi mọi `newPage()` hoặc `bringToFront` (`0%` `bringToFront`), kiểm soát giới hạn `--max-parallel-tabs` (mặc định `4`, trần cứng `5`) và đề xuất đóng êm tab rảnh trùng lặp qua `Target.closeTarget` (giữ nguyên 100% tab đang bận và tab cá nhân của người dùng).
   - **ChatGPT Plus Dự án `HTPM`**: kiểm tra khóa đúng `g-p-6b093335deb88191accc76e34088233f` (`<= 3` tab), xác minh cờ tự xóa đoạn chat tạm `deleteCurrentConversation` (`keepChat=false`) và phát hiện các tab `/c/<id>` đã tải ảnh xong chưa xóa.
   - **Xoay vòng tài khoản Video**: xác minh đã xoay cạn tuần tự 100% `Gemini Web Pro` (`u/0..u/9`) trước khi mở sang `Google Flow`; trên Flow tự động **loại `capcut274`** (`capcut274` / `capcutvid274`) và kích hoạt đổi nick ngay khi **`video < 20`** hoặc **`image < 5`**.

3. **Kiểm Tra Cổng Dịch Vụ Chỉ Đọc (`--probe-live`, HTTP GET timeout `1.5s`)**:
   - Kiểm tra an toàn các cổng `127.0.0.1:17371` (Canvas Agent), `127.0.0.1:9333` (Brave CDP) và `127.0.0.1:3900` (Voice Studio) để sinh lệnh khởi động an toàn (`0% taskkill`) cho dịch vụ còn thiếu.

### Tham Số CLI & Lệnh Vận Hành

| Tham số | Mô tả |
|---|---|
| `--snapshot-json` | Đường dẫn file JSON snapshot trạng thái Canvas, tab Brave CDP và tài khoản |
| `--probe-live` | Tùy chọn đọc HTTP GET timeout `1.5s` kiểm tra cổng `:17371`, `:9333`, `:3900` |
| `--max-parallel-tabs` | Giới hạn tab song song cho phép (mặc định `4`, trần cứng `5`) |
| `--out-plan-json` | Đường dẫn xuất file JSON báo cáo chẩn đoán & kế hoạch dọn sạch |
| `--self-test` | Chạy `18` test cases offline tất định, in `SELF_TEST_OK` và thoát `0` |

```powershell
$py  = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
$doc = "C:\AI\full studio\.agents\skills\infinite-canvas-parallel-studio\scripts\canvas_node_janitor_and_cdp_doctor.py"

# 1) Tự kiểm chứng offline (>= 15 test cases, bắt buộc in SELF_TEST_OK)
& $py -X utf8 $doc --self-test

# 2) Chẩn đoán snapshot Canvas + Brave CDP + xuất kế hoạch dọn sạch
& $py -X utf8 $doc `
  --snapshot-json "C:\AI\full studio\scratch\canvas_cdp_snapshot.json" `
  --max-parallel-tabs 4 `
  --out-plan-json "C:\AI\full studio\scratch\doctor_plan.json"

# 3) Kiểm tra sống 3 cổng (:17371 / :9333 / :3900) chế độ chỉ đọc 1.5s
& $py -X utf8 $doc --probe-live --max-parallel-tabs 4 --out-plan-json "C:\AI\full studio\scratch\live_doctor_plan.json"
```

---

## Công Cụ V18 — Định Tuyến Tài Sản Hàng Loạt, Khử Trùng Lặp SHA-256 & Phân Tách Kho `9x16` / `Ngang_16x9` Trên SSD

- **Script V18**: [`scripts/batch_asset_naming_and_checksum_router.py`](./scripts/batch_asset_naming_and_checksum_router.py) — Python 3.11 thuần thư viện chuẩn (`UTF-8`, `0% taskkill`), hoạt động mặc định ở chế độ lập kế hoạch an toàn và hỗ trợ cờ `--execute-copy` để sao chép xác thực lại SHA-256 sang SSD cục bộ.

### Tính Năng Cốt Lõi V18

1. **Khử Trùng Lặp SHA-256 & Xác Thực Toàn Vẹn**:
   - Tự động tính `hashlib.sha256` trực tiếp từ file trên đĩa (hoặc đối chiếu với `sha256` khai báo), bắt lỗi `CHECKSUM_MISMATCH` và file rỗng `ZERO_BYTE_FILE`.
   - Khử trùng lặp theo SHA-256 toàn lô ảnh ChatGPT `HTPM` và clip Gemini Pro `u/0..u/9` / Google Flow, giữ bản gốc duy nhất trong `sha256_index`, ghi rõ `canonical_asset_id` / `canonical_target_path` và dung lượng tiết kiệm (`bytes_saved_by_sha256_dedup`).
   - Chặn ngay va chạm trùng byte nhưng gắn ngược khung hình (`DUPLICATE_CROSS_ASPECT_COLLISION`) và xung đột cùng tên `SP_*_CUTOUT.png` nhưng khác SHA-256 (`SKU_FILENAME_CHECKSUM_CONFLICT`).

2. **Định Tuyến Chuẩn Hóa Tên & Tự Động Phân Tách Kho `9x16` / `Ngang_16x9` Trên SSD**:
   - Chặn đường dẫn staging trên ổ mạng Google Drive `Z:\` (`NON_SSD_CLOUD_STAGING_PATH`), bắt buộc gom file trung gian về SSD cục bộ theo cấu trúc:
     - `00_Locked_SKU_Cutouts/` — giữ nguyên tên `SP_*_CUTOUT.png` thật.
     - `01_Ref_Images/ChatGPT_HTPM/` — ảnh từ ChatGPT Plus Dự án `HTPM` (`g-p-6b093335deb88191accc76e34088233f`) và `01_Ref_Images/Fallback_Images/` cho ảnh dự phòng.
     - `02_Videos/9x16/` (`1080×1920`) và `02_Videos/Ngang_16x9/` (`1920×1080`) — tự động phân tách clip Gemini Web Pro `u/0..u/9` & Google Flow chế độ `Thành phần` (`videoMode: "reference"`, `<= 3` Ingredients), kèm báo cáo `dual_format_audit` phát hiện cảnh thiếu bản dọc hoặc thiếu bản ngang.
     - `03_Final_Staging/` & `03_Final_Staging/Ngang/` — sinh và kiểm chuẩn tên bàn giao `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` (bản ngang bắt buộc trong `Ngang\`).
   - Gom sẵn danh sách `canvas_cleanup_handoff.node_ids` cho `cleanup_exported_canvas_nodes()`.

3. **Cổng Tiền Kiểm Quy Chuẩn Studio Tích Hợp**:
   - **Khóa SKU thật**: mọi cảnh `has_product: true` bắt buộc có `SP_*_CUTOUT.png`.
   - **5 Vùng Đen Cấm `9:16` (`1080×1920`)**: kiểm tra mọi `overlay_boxes` nằm gọn trong vùng an toàn (`X=54..884, Y=250..1545`; nửa trên `Y<860` cho phép tới `X<=1024`).
   - **`0% Bling` cho `AVPM` (An Vượng Pharma)**: tự động chặn mọi ảnh/clip/hiệu ứng mang `Bling` / `Gold Glitter` / `kim tuyến` khi thương hiệu hoặc slug thuộc `AVPM`.

### Tham Số CLI & Lệnh Vận Hành

| Tham số | Mô tả |
|---|---|
| `--downloads-json` | File JSON danh sách ảnh ChatGPT `HTPM`, `SP_*_CUTOUT.png`, clip Gemini `u/0..u/9` & Google Flow đã tải |
| `--project-slug` | Slug dự án trên SSD (tự chuẩn hóa & chống path traversal) |
| `--ssd-staging-dir` | Thư mục gốc staging trên SSD cục bộ (cấm ổ mạng `Z:\`) |
| `--out-manifest-json` | Đường dẫn xuất manifest JSON định tuyến, bảng `sha256_index` & báo cáo kiểm chuẩn |
| `--execute-copy` | Tùy chọn thực thi sao chép file duy nhất sang SSD và xác thực lại SHA-256 sau khi chép |
| `--self-test` | Chạy `18` ca kiểm thử offline tất định, in `SELF_TEST_OK` và thoát `0` |

```powershell
$py     = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
$router = "C:\AI\full studio\.agents\skills\infinite-canvas-parallel-studio\scripts\batch_asset_naming_and_checksum_router.py"

# 1) Tự kiểm chứng offline (18 test cases, bắt buộc in SELF_TEST_OK)
& $py -X utf8 $router --self-test

# 2) Lập kế hoạch định tuyến + khử trùng lặp SHA-256 & tách kho 9x16 / Ngang_16x9
& $py -X utf8 $router `
  --downloads-json "C:\AI\full studio\scratch\downloads_batch.json" `
  --project-slug "htpm_5_san_pham_tuoi_25" `
  --ssd-staging-dir "C:\AI\full studio\scratch\ssd_staging" `
  --out-manifest-json "C:\AI\full studio\scratch\router_manifest.json"

# 3) Thực thi sao chép file duy nhất về SSD kèm xác thực lại SHA-256
& $py -X utf8 $router `
  --downloads-json "C:\AI\full studio\scratch\downloads_batch.json" `
  --project-slug "htpm_5_san_pham_tuoi_25" `
  --ssd-staging-dir "C:\AI\full studio\scratch\ssd_staging" `
  --out-manifest-json "C:\AI\full studio\scratch\router_manifest.json" `
  --execute-copy
```

---

## Công Cụ V21 — Tự Động Viết Lại Prompt Bị Kiểm Duyệt, Khóa Bàn Trống & `0% Bling` AVPM

- **Script V21**: [`scripts/prompt_retry_and_moderation_rephraser.py`](./scripts/prompt_retry_and_moderation_rephraser.py) — Python 3.11 thuần thư viện chuẩn (`UTF-8`, `0% taskkill`), chuyên viết lại tinh tế các prompt tạo ảnh/video AI bị bộ lọc an toàn hiểu nhầm mà vẫn giữ nguyên `100%` ý đồ cảnh quay và khóa chặt quy chuẩn Studio.

### Tính Năng Cốt Lõi V21

1. **Chuyển Thuật Ngữ Giải Phẫu / Triệu Chứng → Ngôn Ngữ Điện Ảnh Đời Thường An Toàn (Song Ngữ VI + EN)**:
   - Tự động nhận diện và thay thế các nhóm từ nhạy cảm dễ bị hiểu nhầm (`viêm nhiễm phụ khoa`, `vùng kín`, `khí hư`, `đau bụng kinh`, `nam khoa`, `kim tiêm`, `máu`, `vết thương hở`, `viên thuốc rời`, `trẻ em cởi trần`...) sang mô tả sinh hoạt đời thường ấm áp, trang phục kín đáo và ánh sáng điện ảnh tự nhiên.
   - Bảo toàn nguyên vẹn **ý đồ cảnh quay**: cỡ cảnh (`T` / `Tr` / `C`), chuyển động camera (`push-in`, `pan`, `orbit`...), ánh sáng, bối cảnh, thẻ `@[node:...]` (`<= 3` Ingredients) và tên `SP_*_CUTOUT.png`.
   - Hỗ trợ leo thang viết lại theo số lần thử `attempt` (`1`: `soft_everyday_cinematic` → `2`: `waist_up_editorial_shift` + `Zero Lip-Sync` → `3`: `symbolic_environment_cutaway`).

2. **Khóa Bàn Trống (`Empty Desk Lock`), Khóa `SP_*_CUTOUT.png` & `0% Bling` Cho `AVPM`**:
   - Dọn sạch mô tả chai lọ không nhãn, hộp giả hay giấy tờ bừa bộn trên bàn tư vấn (`trên bàn có lọ thuốc không nhãn` → khóa mặt bàn trống trơn sạch sẽ).
   - Khi `has_product: true`, bắt buộc phải có `SP_*_CUTOUT.png` thật (thiếu hoặc sai chuẩn bị chặn `BLOCKED_NO_SKU_REF` / `BLOCKED_SKU_REF_NOT_CUTOUT`).
   - Khi thương hiệu là **`AVPM` / An Vượng Pharma**: tự động gỡ sạch `100%` từ khóa `Bling` / `Gold Glitter` / `kim tuyến` / `lấp lánh` và chèn mô tả ánh sáng tự nhiên bề mặt lì sạch tinh tế (không để lọt bất kỳ từ khóa Bling nào vào prompt đầu ra; chặn `BLOCKED_AVPM_ZERO_BLING_VIOLATION` nếu cố tình ép `enable_bling: true`).

3. **Tối Ưu Theo Nhà Cung Cấp (`--provider`) & Kiểm Chuẩn Toàn Diện**:
   - `chatgpt-htpm`: khóa Dự án `HTPM` (`g-p-6b093335deb88191accc76e34088233f`), `<= 3` tab nền `createBackgroundPage`, tự xóa chat tạm `deleteCurrentConversation`.
   - `gemini-pro`: khóa xoay vòng `u/0..u/9`, `Zero Lip-Sync` (khi không có thoại) và tách 2 bản `9:16` + `16:9` (`Ngang\`).
   - `flow`: bắt buộc chế độ Thành phần (`videoMode: "reference"`), chặn nếu vượt `> 3` Ingredients hoặc dùng chế độ `frames`, tách `9:16` + `16:9` (`Ngang\`).
   - `muse`: tinh gọn mô tả điện ảnh và giữ `referenceNodeIds`.
   - Kiểm tra **5 Vùng Đen Cấm `9:16`** (`X=54..884, Y=250..1545`; nửa trên `Y<860` cho phép `X<=1024`) và chuẩn tên bàn giao `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` + `Ngang\`.

### Tham Số CLI & Lệnh Vận Hành

| Tham số | Mô tả |
|---|---|
| `--failed-prompts-json` | Đường dẫn file JSON danh sách prompt bị bộ lọc an toàn AI chặn/từ chối |
| `--provider` | Nhà cung cấp mục tiêu: `chatgpt-htpm`, `gemini-pro`, `flow`, hoặc `muse` |
| `--brand` | Thương hiệu (vd: `AVPM`, `HTPM`, `VietHan`, `ThienTrang`) |
| `--out-rephrased-json` | Đường dẫn file JSON xuất prompt đã viết lại an toàn kèm kế hoạch thử lại |
| `--self-test` | Chạy `18` ca kiểm thử offline tất định, in `SELF_TEST_OK` và thoát `0` |

```powershell
$py       = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
$rephrase = "C:\AI\full studio\.agents\skills\infinite-canvas-parallel-studio\scripts\prompt_retry_and_moderation_rephraser.py"

# 1) Tự kiểm chứng offline (18 test cases, bắt buộc in SELF_TEST_OK)
& $py -X utf8 $rephrase --self-test

# 2) Viết lại batch prompt bị từ chối cho AVPM qua Google Flow (khóa bàn trống + 0% Bling)
& $py -X utf8 $rephrase `
  --failed-prompts-json "C:\AI\full studio\scratch\failed_prompts.json" `
  --provider flow `
  --brand AVPM `
  --out-rephrased-json "C:\AI\full studio\scratch\rephrased_retry.json"
```

---

## Công Cụ V25 — Khử Trùng Lặp Ảnh Tham Chiếu & Nén Thông Minh Vào Giới Hạn `3 @mention Ingredients` (Auto J-Cut `SKU_REF` + Khóa Bàn Trống)

- **Script V25**: [`scripts/ingredient_ref_image_dedup_and_slot_packer.py`](./scripts/ingredient_ref_image_dedup_and_slot_packer.py) — Python 3.11 thuần thư viện chuẩn (`UTF-8`, `0% taskkill`), tự động nén các cảnh cần `> 3` thực thể về giới hạn cứng `<= 3 @mention Ingredients` (`@[node:<id>]`) của Google Flow chế độ `Thành phần` (`videoMode: "reference"`).

### Tính Năng Cốt Lõi V25

1. **Khử Trùng Lặp Thực Thể & Ảnh Tham Chiếu (`deduplicate_entities`)**:
   - Hợp nhất tức thì các thực thể trùng theo `sha256`, `node_id`, `ref_image`, `SP_*_CUTOUT.png`, `entity_id` hoặc tên/alias Tiếng Việt không dấu (giữ bản giàu dữ liệu nhất, chặn ngay `BLOCKED_SKU_IDENTITY_CONFLICT` nếu 2 SKU khác nhau dùng chung `node_id` hoặc `sha256`).
   - Khử trùng lặp chéo giữa các cảnh (`cross-shot composite dedup`): nhiều cảnh dùng chung cùng tổ hợp `nhân vật + trang phục` hoặc `nhân vật + bối cảnh` chỉ sinh đúng `1` job tạo ảnh tham chiếu hợp nhất trên **ChatGPT Plus Dự án `HTPM`** (`g-p-6b093335deb88191accc76e34088233f`, `<= 3` tab nền `createBackgroundPage`, tự xóa chat tạm `deleteCurrentConversation`).

2. **Thuật Toán Nén 4 Tầng (`<= --max-slots 3`) + Bảo Toàn `SP_*_CUTOUT.png`**:
   - **Tầng 1 — Tỉa vật thừa & đẩy thẻ phong cách ra văn bản**: Các thẻ `lighting`, `mood`, `camera`, `color_palette` (`style_note`) được chuyển sang phần text của `packed_prompt` (`0` slot tiêu tốn); toàn bộ chai lọ không nhãn / giấy tờ bừa bộn bị dọn sạch.
   - **Tầng 2 — Gộp phụ kiện cùng nhân vật & bối cảnh**: Tự động gộp `face + outfit + hair + pose` theo `owner_id` thành `COMP_CHAR_*` (`1` slot), và `setting + prop` thành `COMP_ENV_*` (`1` slot); tuyệt đối **không** nén `SP_*_CUTOUT.png` vào ảnh AI tổng hợp.
   - **Tầng 3 — Tự động tách J-Cut cảnh cận có `SKU_REF` & Khóa bàn trống ở cảnh 2–3 người**:
     - Khi cảnh có sản phẩm (`has_product=True`) vượt `--max-slots` (đặc biệt cảnh `2–3` người + bối cảnh + `SP_*_CUTOUT.png`), tự động tách làm 2 shot chuẩn dựng phim:
       - **`<id>_A_MAIN`**: Cảnh `2–3` người thoại (`Tr`/`T`) **khóa bàn trống 100%** (`empty_desk_lock.applied=true`, 0 hộp giả, `has_product=False`, `<= max_slots` Ingredients).
       - **`<id>_B_JCUT_SKU`**: Cảnh **J-Cut cận cảnh (`C`)** (`jcut.audio_lead_sec = 0.4s`, `Zero Lip-Sync`), giữ slot trực tiếp bất biến cho **`SP_*_CUTOUT.png`** + tay/chủ thể + bề mặt sạch (`<= max_slots` Ingredients).
   - **Tầng 4 — Gộp neo nhân vật/nhóm & Tách Coverage dự phòng**: Gộp `person + setting` (`COMP_ANCHOR_*`), nhóm nhân vật (`COMP_GROUP_*`) hoặc tách `coverage_split` khi `--max-slots` nhỏ (`1..2`), bảo đảm `100%` cảnh xuất ra không bao giờ vượt quá `--max-slots`.

3. **Cổng Kiểm Chuẩn Toàn Diện Chuẩn Studio**:
   - Khóa cứng `SP_*_CUTOUT.png` (`BLOCKED_NO_SKU_REF`, `BLOCKED_SKU_REF_NOT_CUTOUT`), cấm `videoMode: "frames"` (`BLOCKED_FLOW_FORBIDDEN_FRAMES_MODE`).
   - Khóa **`0% Bling` cho `AVPM`** (làm sạch cả `packed_prompt` lẫn prompt tạo ảnh hợp nhất ChatGPT `HTPM`).
   - Kiểm tra **5 Vùng Đen Cấm `9:16`** (`1080×1920`, vùng an toàn `X=54..884, Y=250..1545`; nửa trên `Y<860` cho phép `X<=1024`).
   - Kiểm chuẩn & gợi ý đường dẫn bàn giao `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` + `Ngang\` (`16:9`), xuất kèm `canvas_cleanup_handoff` cho `cleanup_exported_canvas_nodes()`.

### Tham Số CLI & Lệnh Vận Hành

| Tham số | Mô tả |
|---|---|
| `--shot-entities-json` | File JSON danh sách cảnh và toàn bộ thực thể / ảnh tham chiếu cần dùng |
| `--max-slots` | Giới hạn slot `@mention Ingredients` tối đa mỗi cảnh (`1..3`, mặc định `3`) |
| `--brand` | Thương hiệu chiến dịch (vd: `AVPM`, `HTPM`, `VietHan`, `ThienTrang`) |
| `--out-packed-json` | Đường dẫn xuất kế hoạch JSON đã khử trùng lặp, nén slot, tách J-Cut & danh sách job ChatGPT `HTPM` |
| `--self-test` | Chạy `18` ca kiểm thử offline tất định, in `SELF_TEST_OK` và thoát `0` |

```powershell
$py     = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
$packer = "C:\AI\full studio\.agents\skills\infinite-canvas-parallel-studio\scripts\ingredient_ref_image_dedup_and_slot_packer.py"

# 1) Tự kiểm chứng offline (18 test cases, bắt buộc in SELF_TEST_OK)
& $py -X utf8 $packer --self-test

# 2) Khử trùng lặp + nén thực thể >3 vào <=3 Ingredients (tự tách J-Cut SKU & khóa bàn trống cảnh 2-3 người)
& $py -X utf8 $packer `
  --shot-entities-json "C:\AI\full studio\scratch\shot_entities.json" `
  --max-slots 3 `
  --brand AVPM `
  --out-packed-json "C:\AI\full studio\scratch\packed_slots.json"
```



