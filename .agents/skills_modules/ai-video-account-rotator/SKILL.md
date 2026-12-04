---
name: ai-video-account-rotator
description: >-
  Điều phối thứ tự & xoay vòng tài khoản tạo ảnh / video AI chuẩn Full Studio
  (ChatGPT Plus HTPM → Gemini Web Pro u/0..u/9 → Google Flow Thành phần →
  Sora → Muse), phân bổ batch song song 2-5 tab, giám sát quota và tự động
  chuyển nick khi cạn điểm.
---

# AI Video & Image Account Rotator — Skill V8

> [!IMPORTANT]
> Skill này là **bộ quy tắc khóa cứng** (Hard-Lock) cho mọi tác vụ sinh ảnh
> và video AI trên toàn hệ thống Full Studio. Mọi agent/subagent khi cần tạo
> ảnh hoặc video AI **bắt buộc** tuân thủ thứ tự ưu tiên, giới hạn quota và
> cơ chế xoay vòng tài khoản được định nghĩa ở đây.

---

## 1. Kiến Trúc Tổng Quan — Chuỗi Dự Phòng

```
┌─────────────────────────────────────────────────────────────────────┐
│                      TẠO ẢNH (Image)                              │
│  Tầng 1 ★ ChatGPT Plus HTPM (3 tab //)                            │
│  Tầng 2   Gemini Image 2.1 (flow::flow-nano-banana-2-1)           │
│  Tầng 3   Google Flow Nano Banana Pro (flow::flow-nano-banana-pro) │
│  Tầng 4   Muse (muse::muse-image)                                 │
├─────────────────────────────────────────────────────────────────────┤
│                      TẠO VIDEO (Video)                             │
│  Tầng 1 ★ Gemini Web Pro u/0..u/9 (10s/15s, cạn sạch 10 nick)    │
│  Tầng 2   Google Flow Thành phần (flow::flow-omni-1.2-flash)      │
│  Tầng 3   Sora (sora::sora-video)                                 │
│  Tầng 4   Muse (muse::muse-video)                                 │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. Quy Tắc Khóa Cứng — Tạo Ảnh AI

### 2.1 Tầng 1 — ChatGPT Plus Dự Án `HTPM` (Ưu Tiên Số 1)

| Thuộc tính | Giá trị khóa cứng |
|---|---|
| Nhà cung cấp | `chatgpt::chatgpt-image` |
| Trình duyệt | Brave `:9333` (cửa sổ đã đăng nhập ChatGPT Plus) |
| Dự án bắt buộc | **`HTPM`** — `https://chatgpt.com/g/g-p-6b093335deb88191accc76e34088233f/project` |
| Song song tối đa | **3 tab** đồng thời (mỗi tab 1 cuộc trò chuyện riêng) |
| Module Python | `ai_ref_video.generate_ref_images_parallel_batch(..., max_workers=3)` |
| Tự xóa chat tạm | **BẮT BUỘC 100%** — Gọi `deleteCurrentConversation` (`chatgpt-driver.js` / `chatgpt-page-driver.js`) ngay sau khi tải xong ảnh để giữ sạch bộ nhớ dự án `HTPM` |
| Dọn Canvas | Gọi `cleanup_exported_canvas_nodes()` ngay sau khi xuất file ra đĩa (giữ bảng Infinite Canvas luôn sạch 1 node) |

> [!CAUTION]
> **Tuyệt đối KHÔNG** mở ChatGPT ngoài Dự án `HTPM`. Mọi cuộc trò chuyện
> tạo ảnh tạm phải nằm **bên trong** dự án và bị xóa ngay khi xong.

### 2.2 Tầng 2–4 — Dự Phòng Tuần Tự

Chỉ chuyển sang tầng tiếp theo khi tầng trước **lỗi / quá tải / hết điểm**:

| Tầng | Nhà cung cấp | Ghi chú |
|---|---|---|
| 2 | `gemini::gemini-image` / `flow::flow-nano-banana-2-1` | Gemini Image 2.1 |
| 3 | `flow::flow-nano-banana-pro` | Nano Banana Pro trên Google Flow |
| 4 | `muse::muse-image` | Dự phòng cuối cùng |

---

## 3. Quy Tắc Khóa Cứng — Tạo Video AI

### 3.1 Tầng 1 — Gemini Web Pro `u/0..u/9` (Ưu Tiên Số 1)

| Thuộc tính | Giá trị khóa cứng |
|---|---|
| Kênh | Gemini Web (giao diện web `gemini.google.com`) qua trình duyệt Brave `:9333` |
| Tài khoản | 10 profile Google: `u/0`, `u/1`, `u/2`, … `u/9` |
| Thời lượng clip | `10s` hoặc `15s` tùy nội dung cảnh |
| Chiến lược xoay | **Chạy cạn sạch 100%** từng nick theo thứ tự `u/0 → u/1 → … → u/9` trước khi chuyển sang Tầng 2 (Google Flow). Một nick coi là "cạn" khi đã dùng hết lượt tạo video miễn phí trong ngày/kỳ hạn mức. |
| Song song | Tối đa **2 tab** song song (2 nick khác nhau) |

> [!WARNING]
> **KHÔNG được nhảy sang Google Flow khi còn bất kỳ nick Gemini Web Pro nào
> chưa cạn điểm.** Phải dùng hết `u/0..u/9` trước.

### 3.2 Tầng 2 — Google Flow `Thành Phần` (Ingredients)

| Thuộc tính | Giá trị khóa cứng |
|---|---|
| Nhà cung cấp | `flow::flow-omni-1.2-flash` |
| Chế độ ảnh tham chiếu | **`Thành phần` (`Ingredients`)** — TUYỆT ĐỐI KHÔNG dùng `Khung hình` (Start/End Frame) |
| Giới hạn `@mention` | Tối đa **3** `reference_ids` (ảnh thành phần) trên mỗi prompt |
| Thời lượng | Tính giây tối ưu `calc_optimal_flow_seconds` vừa khít nhu cầu timeline (`1s..15s`) |
| Xoay vòng tài khoản | `capcutvid274@gmail.com` → `hangndna@gmail.com` → nick dự phòng tiếp theo |
| Ngưỡng đổi nick | Chuyển khi nick hiện tại còn **`video < 20`** điểm HOẶC **`image < 5`** điểm |
| Song song tối đa | **4 tab × 4 Dự án Flow** độc lập (gói AI Ultra) |
| Module Python | `ai_ref_video.generate_videos_parallel_batch(..., max_workers=4)` |
| Xuất 2 định dạng | **BẮT BUỘC** tạo riêng **2 lượt độc lập** cho mỗi cảnh: (1) `9:16` dọc 1080×1920 — lưu gốc thư mục nhãn hàng; (2) `16:9` ngang 1920×1080 — lưu vào thư mục con `Ngang\` |

> [!CAUTION]
> Nếu prompt mô tả bao bì / hộp sản phẩm mà **KHÔNG** kèm `SKU_REF`
> (`SP_*_CUTOUT.png` hoặc ảnh sản phẩm thật), hệ thống **PHẢI cảnh báo lỗi**
> và dừng tạo video cho cảnh đó (tránh sinh hộp giả chữ sai).

### 3.3 Tầng 3–4 — Dự Phòng

| Tầng | Nhà cung cấp | Ghi chú |
|---|---|---|
| 3 | `sora::sora-video` | Sora — khi Flow lỗi / quá tải |
| 4 | `muse::muse-video` | Muse — dự phòng cuối (vẫn truyền `referenceNodeIds`) |

---

## 4. Quy Tắc Chung Áp Dụng Cả Ảnh & Video

### 4.1 Render Trung Gian & Xuất Final

- Mọi file trung gian (clip AI thô, ảnh ref) → ổ cục bộ `d:\AI\full studio` (tốc độ cao, tránh nghẽn Google Drive `Z:\`).
- Encoder phần cứng GPU: `h264_nvenc -preset p5 -rc vbr -cq 18 -b:v 0` (RTX 4070 12GB).
- Sau khi xuất Master → chép sang `Z:\Drive của tôi\AI_Full_Studio\04_Videos_Final\` và thư mục nhãn hàng tương ứng.

### 4.2 Đặt Tên & Lưu Trữ

- Công thức: `<YYMMDD> <Thương hiệu> <tên tiếng Việt có dấu> final.mp4`
- Lưu đúng thư mục riêng nhãn hàng (xem `GEMINI.md` §0).
- Gắn nút `📂 Mở vị trí tệp` qua MCP `show_file_location_card`.

### 4.3 Kiểm Tra SKU Sản Phẩm

Trước khi tạo bất kỳ cảnh giới thiệu sản phẩm nào:
1. Xác nhận ảnh cutout `SP_*_CUTOUT.png` đã sẵn sàng trong `brand_kits/`.
2. Truyền ảnh đó làm `reference_id` ở chế độ `Thành phần`.
3. Nếu thiếu → dừng lại, cảnh báo, yêu cầu bổ sung.

---

## 5. Sơ Đồ Quyết Định Xoay Vòng

```mermaid
flowchart TD
    START([Tác vụ sinh Media AI]) --> MODE{Loại?}
    MODE -->|Ảnh| IMG_T1[Tầng 1: ChatGPT Plus HTPM<br>3 tab song song]
    MODE -->|Video| VID_T1[Tầng 1: Gemini Web Pro<br>u/0 → u/9 cạn sạch]

    IMG_T1 -->|OK| DONE([✅ Xuất ảnh])
    IMG_T1 -->|Lỗi/Hết điểm| IMG_T2[Tầng 2: Gemini Image 2.1]
    IMG_T2 -->|OK| DONE
    IMG_T2 -->|Lỗi| IMG_T3[Tầng 3: Flow Nano Banana Pro]
    IMG_T3 -->|OK| DONE
    IMG_T3 -->|Lỗi| IMG_T4[Tầng 4: Muse Image]
    IMG_T4 --> DONE

    VID_T1 -->|Cạn 10 nick| VID_T2[Tầng 2: Google Flow<br>Thành phần ≤3 refs<br>capcutvid274 → hangndna → ...]
    VID_T1 -->|OK| VID_OUT
    VID_T2 -->|OK| VID_OUT
    VID_T2 -->|Lỗi/Hết điểm| VID_T3[Tầng 3: Sora]
    VID_T3 -->|OK| VID_OUT
    VID_T3 -->|Lỗi| VID_T4[Tầng 4: Muse Video]
    VID_T4 --> VID_OUT

    VID_OUT([✅ Xuất video<br>9:16 + 16:9 Ngang])
```

---

## 6. Công Cụ V8 — `scripts/multi_account_quota_scheduler.py`

Script Python CLI tự động lập kế hoạch phân bổ batch ảnh/video qua các tài
khoản còn điểm.

### Cách dùng

```bash
# Lập kế hoạch tạo video cho danh sách cảnh
python scripts/multi_account_quota_scheduler.py \
  --mode video \
  --scenes-json scenes.json \
  --out-plan plan.json

# Lập kế hoạch tạo ảnh
python scripts/multi_account_quota_scheduler.py \
  --mode image \
  --scenes-json refs.json \
  --out-plan plan.json

# Chạy self-test xác nhận logic
python scripts/multi_account_quota_scheduler.py --self-test
```

### Đầu vào `--scenes-json`

```json
[
  {
    "scene_id": "S01",
    "prompt": "Dược sĩ cầm hộp sản phẩm SP_COLLAGEN_CUTOUT.png giới thiệu",
    "duration_hint_s": 10,
    "reference_ids": ["SP_COLLAGEN_CUTOUT.png"],
    "aspect": "9:16"
  }
]
```

### Đầu ra `--out-plan`

```json
{
  "mode": "video",
  "batches": [
    {
      "tier": 1,
      "provider": "gemini-web-pro",
      "account": "u/0",
      "scenes": ["S01", "S02"],
      "parallel_tabs": 2
    }
  ],
  "warnings": []
}
```

| Tham số CLI | Mô tả |
|---|---|
| `--mode` | `image` hoặc `video` |
| `--scenes-json` | Đường dẫn file JSON danh sách cảnh |
| `--out-plan` | Đường dẫn file JSON kế hoạch đầu ra |
| `--self-test` | Chạy bộ kiểm thử nội bộ, in `SELF_TEST_OK` và exit 0 nếu pass |

---

## 7. Tham Chiếu Nhanh

| Mục | Đường dẫn |
|---|---|
| Module Python chính | `d:\AI\full studio\edit\canvas-tools\ai_ref_video.py` |
| ChatGPT driver | `chatgpt-driver.js` / `chatgpt-page-driver.js` |
| Flow driver CDP | `flow-driver.js` (Brave `:9333`) |
| Kho ảnh sản phẩm cutout | `brand_kits/` + `cutout_product_png.py` (IS-Net 1024px) |
| Vùng an toàn 9:16 | `safe_zone_9x16.py` + `vung_an_toan_tiktok_reels_1080x1920.png` |
| Skill liên quan | `an-vuong-daily-autopilot`, `talking-head-v3`, `tvc-qc-san-pham` |

---

## Công Cụ V16 — Sổ Cái Khóa Thép Bào Sạch Gemini u/0..u/9 Trước Khi Mở Flow

Script `scripts/gemini_u0_u9_exhaustion_tracker.py` là **trạm kiểm soát & sổ cái khóa thép V16** buộc mọi quy trình tạo video AI phải xoay cạn `100%` dàn `10/10` tài khoản `Gemini Web Pro (u/0..u/9)` trước khi được phép mở khóa tầng 2 `Google Flow` và tầng 3 `Muse`.

### 1. Cơ Chế Khóa Thép V16

1. **Cổng Chặn Tuyệt Đối (`NO_PREMATURE_FLOW_CALL`, `exit 2`)**:
   - Sổ cái chuẩn hóa đầy đủ cả `10` hồ sơ `u/0, u/1, ..., u/9` (hồ sơ nào thiếu trong JSON đầu vào tự động gắn `exhausted: false` để chống lọt lưới).
   - Chỉ cần **bất kỳ** nick nào trong `u/0..u/9` vẫn chưa báo hết hạn mức (`exhausted: false`), mọi yêu cầu nhảy cóc gọi thẳng `flow-driver.js`, `google-flow`, `sora` hay `muse` (qua `--target-driver`, `--target-provider`, `--force-flow` hoặc cờ trong `--ledger-json`) đều bị **chặn tức thì với mã thoát `2`** (`NO_PREMATURE_FLOW_CALL`).
2. **Chia `2–5` Tab Ngầm `createBackgroundPage` (`0%` Cướp Chuột) Trên Brave `:9333`**:
   - Phân bổ song song các cảnh qua `2–5` tab ngầm `createBackgroundPage` (`background: true`, `bringToFront: false`, `mouse_steal_pct: 0`) chạy trên các profile `u/0..u/9` còn sống.
   - Hỗ trợ `--clip-duration {10, 15, 5}`: ở tầng Gemini Web Pro giữ `10s/15s` (tự quy đổi yêu cầu `5s` thành `10s`); khi sang Google Flow giữ chính xác `5s/10s/15s`.
3. **Mở Khóa Tuần Tự `Google Flow → Muse` Khi Đủ `10/10` `exhausted: true`**:
   - **Loại vĩnh viễn `capcut274` (`capcut274` / `capcutvid274`)** kể cả khi sổ cái ghi dư điểm.
   - **Tự động đổi nick Flow** ngay khi `video_credits < 20` hoặc `image_credits < 5`.
   - **Khóa cứng chế độ `Thành phần` (`videoMode: "reference"`)**, khử trùng và giới hạn tối đa `3` `@[node:...]` Ingredients (ưu tiên giữ `SP_*_CUTOUT.png`), xuất 2 lượt độc lập `9:16` + `16:9` (`Ngang\`), và tự động chuyển dự phòng cuối sang `Muse` (`muse::muse-video`) khi mọi nick Flow hợp lệ đều dưới ngưỡng.

### 2. Cách Dùng CLI

```powershell
$py = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
$t  = "C:\AI\full studio\.agents\skills\ai-video-account-rotator\scripts\gemini_u0_u9_exhaustion_tracker.py"

# 1. Chạy bộ kiểm chứng >= 18 test cases (bao gồm chặn exit 2 khi u/7 còn lượt, loại capcut274, chia 4 tab ngầm)
& $py -X utf8 $t --self-test

# 2. Điều phối 8 cảnh song song qua 4 tab ngầm createBackgroundPage trên dàn Gemini u/0..u/9
& $py -X utf8 $t --ledger-json ledger.json --shots-count 8 --clip-duration 10 --parallel-tabs 4 --out-dispatch-json dispatch.json

# 3. Kiểm tra cổng chặn khi có yêu cầu gọi tắt flow-driver.js lúc u/0..u/9 chưa cạn (trả exit 2 nếu còn nick sống)
& $py -X utf8 $t --ledger-json ledger.json --shots-count 4 --clip-duration 5 --parallel-tabs 4 --target-driver flow-driver.js --out-dispatch-json gate_check.json
```

| Tham số CLI | Ý nghĩa |
|---|---|
| `--ledger-json` | Đường dẫn JSON sổ cái trạng thái `u/0..u/9` và tài khoản Google Flow |
| `--shots-count` | Tổng số cảnh cần tạo video |
| `--clip-duration` | Thời lượng mong muốn (`10`, `15`, hoặc `5` giây) |
| `--parallel-tabs` | Số tab ngầm `createBackgroundPage` chạy song song (`2..5`, mặc định `4`) |
| `--out-dispatch-json` | File JSON xuất kế hoạch điều phối hoặc biên bản chặn `NO_PREMATURE_FLOW_CALL` |
| `--self-test` | Kiểm chứng toàn bộ quy tắc khóa thép V16 (`>= 18` cases), in `SELF_TEST_OK` (`exit 0`) |

---

## Công Cụ V22 — Bộ Cân Bằng Tải Hàng Đợi Tab Ngầm Brave CDP `:9333`

Script `scripts/brave_cdp_tab_pool_load_balancer.py` là **bộ cân bằng tải hàng đợi tạo ảnh & video song song chuẩn V22 Centennial** điều phối trên **`2–5` tab ngầm `createBackgroundPage` (`0%` cướp chuột)** của trình duyệt Brave `:9333`, kết hợp kiểm định tự xóa chat tạm Dự án `HTPM`, khóa chuỗi `Gemini Pro u/0..u/9 → Google Flow → Muse` và toàn bộ hàng rào tuân thủ V22.

### 1. Tính Năng Cốt Lõi V22

1. **Tab Pool Ngầm `2–5` Tab (`createBackgroundPage`, `0%` Cướp Chuột) Trên Brave `:9333`**:
   - Khóa cứng `--pool-size` trong dải `[2..5]` (mặc định `4`), mở mọi tab bằng `Target.createTarget` với `background: true`, `bring_to_front: false`, `focus_steal: false`, `mouse_steal_pct: 0`.
   - Phân bổ tác vụ hỗn hợp (ảnh + video) theo thuật toán tải ước tính nhỏ nhất (Earliest-Finish-Time), tự tính `makespan_s`, `speedup_ratio`, `imbalance_ratio` và lịch chạy theo từng `wave` `[start_s, end_s]`.
   - Áp trần song song theo từng nhà cung cấp: **ChatGPT Plus `HTPM` tối đa `3` tab**, **Google Flow AI Ultra tối đa `4` tab × `4` dự án độc lập**, **Gemini Web Pro `u/0..u/9`** không bao giờ trùng hồ sơ `u/k` trong cùng 1 wave.
2. **Kiểm Định Khóa Cứng Dự Án `HTPM` & Tự Xóa Chat Tạm (Tạo Ảnh 4 Tầng)**:
   - Bắt buộc trỏ đúng Dự án `HTPM` (`https://chatgpt.com/g/g-p-6b093335deb88191accc76e34088233f/project`) và gắn móc `deleteCurrentConversation` + `cleanup_exported_canvas_nodes` sau mỗi ảnh. Chặn `exit 2` (`HTPM_PROJECT_URL_VIOLATION` / `HTPM_TEMP_CHAT_DELETE_REQUIRED`) nếu mở sai dự án hoặc tắt tự xóa chat tạm.
   - Tự động trượt dự phòng 4 tầng khi kênh trên lỗi/ngưng: `ChatGPT Plus HTPM → Gemini Image 2.1 → Flow Nano Banana Pro → Muse Image`.
3. **Khóa Chuỗi Video `Gemini Pro u/0..u/9 → Google Flow → Muse`**:
   - Chuẩn hóa đủ `10/10` hồ sơ `u/0..u/9` (hồ sơ thiếu trong `--gemini-profiles-json` tự động coi là còn lượt để chống lọt lưới). Chặn `exit 2` (`NO_PREMATURE_FLOW_CALL`) mọi yêu cầu nhảy cóc sang `flow-driver.js` / Google Flow / Sora / Muse khi chưa cạn `10/10` nick Gemini.
   - Khi đủ `10/10` nick `exhausted: true` → mở khóa **Google Flow Thành phần** (`videoMode: "reference"`, kẹp `<= 3` `@[node:...]` ưu tiên giữ `SP_*_CUTOUT.png`, tự xoay nick khi `video_credits < 20` hoặc `image_credits < 5`, xuất kép `9:16` + `16:9` vào `Ngang\`), và tự động chuyển Tầng 3 `Muse` (`muse::muse-video`) khi mọi nick Flow dưới ngưỡng.
4. **Hàng Rào Tuân Thủ V22 Centennial**:
   - Kiểm tra 5 Vùng Đen Cấm `9:16` (`1080×1920`, vùng an toàn `X=54..884, Y=250..1545`).
   - Khóa ảnh tách nền thật `SP_*_CUTOUT.png` cho mọi cảnh chứa bao bì/hộp/lọ/chai (`SKU_CUTOUT_MISSING`).
   - Cấm tuyệt đối `0% Bling` / Glitter / Kim tuyến cho `AVPM` (`An Vượng Pharma`, mã `AVPM_BLING_FORBIDDEN`).
   - Kiểm tra chuẩn tên `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` và đường dẫn bản ngang `16:9` bắt buộc trong thư mục con `Ngang\`.

### 2. Cách Dùng CLI

```powershell
$py = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
$lb = "C:\AI\full studio\.agents\skills\ai-video-account-rotator\scripts\brave_cdp_tab_pool_load_balancer.py"

# 1. Chạy bộ 20 ca tự kiểm chứng chuẩn V22 (in SELF_TEST_OK, exit 0)
& $py -X utf8 $lb --self-test

# 2. Cân bằng tải hàng đợi ảnh + video trên 4 tab ngầm Brave :9333
& $py -X utf8 $lb `
  --tasks-json tasks.json `
  --pool-size 4 `
  --gemini-profiles-json gemini_profiles.json `
  --out-plan-json plan_v22.json
```

| Tham số CLI | Ý nghĩa |
|---|---|
| `--tasks-json` | File JSON hàng đợi tác vụ ảnh/video (`kind: "image" \| "video"`, prompt, brand, reference_ids, overlay_boxes...) |
| `--pool-size` | Số tab ngầm `createBackgroundPage` chạy song song trên Brave `:9333` trong dải `2..5` (mặc định `4`) |
| `--gemini-profiles-json` | File JSON trạng thái `10` hồ sơ `Gemini Pro u/0..u/9`, danh sách nick Flow & trạng thái kênh ảnh |
| `--out-plan-json` | Đường dẫn file JSON lưu kế hoạch cân bằng tải, lịch `waves` và biên bản kiểm định V22 |
| `--cdp-port` | Cổng Brave CDP (mặc định `9333`) |
| `--self-test` | Chạy `20` ca kiểm thử thực tế V22, in `SELF_TEST_OK` và trả `exit 0` |

---

## Công Cụ V26 — Báo Cáo Hiệu Suất Tiết Kiệm Điểm & Chi Phí Tạo AI Hằng Ngày

Script `scripts/daily_generation_cost_and_credit_efficiency_report.py` là **công cụ kiểm toán & thống kê hiệu suất tiết kiệm điểm tín dụng hằng ngày chuẩn V26 Sovereign**, đo lường chính xác lượng điểm (`credits`) và chi phí (`USD` / `VNĐ`) tiết kiệm được nhờ hai cơ chế cốt lõi của `ai-video-account-rotator`:

1. **Bào sạch `10/10` nick `Gemini Web Pro u/0..u/9` (`0` điểm Flow) trước khi mở `Google Flow`**:
   - Tổng hợp theo từng ngày bản đồ khai thác đầy đủ cả `10` hồ sơ `u/0..u/9` (số clip thành công, lượt lỗi, trạng thái bào cạn `full_10_drained`, điểm Flow tiết kiệm theo chuẩn Naive `10s`/`15s` và cận dưới bảo thủ theo giây tối ưu).
   - Phát hiện và quy đổi thành điểm/USD lãng phí mọi lượt gọi tắt Google Flow / Sora / Muse khi `u/0..u/9` chưa cạn (`NO_PREMATURE_FLOW_CALL`).
2. **Cắt khít giây thực tế `calc_optimal_flow_seconds` trên `Google Flow` & Tầng Ảnh `ChatGPT Plus HTPM`**:
   - So sánh thời lượng gốc Naive (`10s`), thời lượng tối ưu `calc_optimal_flow_seconds(timeline_needed_s)` (`1..15s`, làm tròn lên vừa khít timeline) và thời lượng thực sinh trên Flow; bóc tách rõ điểm tiết kiệm nhờ cắt giây so với điểm rò rỉ do sinh dư giây (`overgeneration_wasted_seconds`, `overgeneration_wasted_credits`) và lượt lỗi đốt điểm (`failed_run_wasted_credits`).
   - Giữ chặt đẳng thức kiểm toán kế toán (`accounting_check_delta == 0.0`): mọi phần tiết kiệm từ `Gemini u/0..u/9`, `calc_optimal_flow_seconds`, tầng ảnh `ChatGPT Plus HTPM` / `Gemini Image 2.1` trừ đi phần vượt Naive và lượt lỗi khớp tuyệt đối với tổng tiết kiệm ròng.
3. **Kiểm Toán Hàng Rào Tuân Thủ V26 Sovereign Trên Nhật Ký Chạy**:
   - Kiểm tra chế độ `Thành phần` (`videoMode: "reference"`), giới hạn `<= 3` `@[node:...]` Ingredients, ngưỡng xoay nick Flow (`video < 20`, `image < 5`) và xuất kép `9:16` + `16:9` (`Ngang\`).
   - Kiểm tra khóa Dự án `HTPM`, tự xóa chat tạm (`deleteCurrentConversation`), dọn Canvas (`cleanup_exported_canvas_nodes`) và tab ngầm Brave `:9333` (`createBackgroundPage`, `2–5` tab, `0%` cướp chuột).
   - Kiểm tra `5` Vùng Đen Cấm `9:16` (`X=54..884, Y=250..1545`), khóa ảnh sản phẩm thật `SP_*_CUTOUT.png`, luật `0% Bling` cho `AVPM` (`An Vượng Pharma`) và chuẩn tên `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` + thư mục con `Ngang\`.

### Cách Dùng CLI

```powershell
$py  = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
$rpt = "C:\AI\full studio\.agents\skills\ai-video-account-rotator\scripts\daily_generation_cost_and_credit_efficiency_report.py"

# 1. Chạy bộ 20 ca kiểm thử thực tế V26 (in SELF_TEST_OK, exit 0)
& $py -X utf8 $rpt --self-test

# 2. Xuất báo cáo Markdown & JSON tổng hợp hiệu suất tiết kiệm điểm hằng ngày
& $py -X utf8 $rpt `
  --run-logs-json run_logs.json `
  --out-report-md daily_efficiency_report.md `
  --out-summary-json daily_efficiency_summary.json

# 3. Bật chế độ khóa tuân thủ chặt (trả exit 2 nếu nhật ký có vi phạm hàng rào V26)
& $py -X utf8 $rpt `
  --run-logs-json run_logs.json `
  --out-report-md daily_efficiency_report.md `
  --out-summary-json daily_efficiency_summary.json `
  --strict-compliance
```

| Tham số CLI | Ý nghĩa |
|---|---|
| `--run-logs-json` | File JSON nhật ký chạy tạo ảnh/video AI hằng ngày (mảng hoặc object chứa `runs`/`logs`/`records`) |
| `--out-report-md` | Đường dẫn file báo cáo Markdown tiếng Việt chi tiết (`7` mục + bảng `u/0..u/9` + khuyến nghị) |
| `--out-summary-json` | Đường dẫn file JSON tổng hợp KPI tiết kiệm điểm, USD/VNĐ, rò rỉ điểm và kiểm toán V26 |
| `--date` | Tùy chọn lọc riêng 1 ngày cụ thể (`YYYY-MM-DD` hoặc `YYMMDD`) |
| `--flow-credit-rate-per-sec` | Đơn giá điểm Flow mỗi giây video (mặc định `2.0` điểm/s) |
| `--default-naive-seconds` | Thời lượng baseline Naive nếu không cắt giây (mặc định `10`s) |
| `--usd-per-credit` / `--vnd-per-usd` | Quy đổi chi phí sang USD (mặc định `$0.01/điểm`) và VNĐ (mặc định `25.500 đ/USD`) |
| `--strict-compliance` | Trả mã thoát `2` nếu phát hiện lỗi cứng vi phạm hàng rào V26 trong nhật ký |
| `--self-test` | Chạy `20` ca kiểm thử thực tế chuẩn V26, in `SELF_TEST_OK` và trả `exit 0` |


