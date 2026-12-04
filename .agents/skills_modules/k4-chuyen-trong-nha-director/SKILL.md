---
name: k4-chuyen-trong-nha-director
description: "Siêu Kỹ Năng #61 (V12) đạo diễn phim ngắn gia đình / Mẹ Chồng Nàng Dâu (K4 - Hằng Thu Pharma & drama triệu view)."
---

# Siêu Kỹ Năng #61 — K4 Chuyện Trong Nhà Director (V12)

Đạo diễn dòng phim ngắn gia đình **K4 - Hằng Thu Pharma** (Mẹ chồng – Nàng dâu – Em chồng – Con trai – Cháu nhỏ) theo công thức drama triệu view. Mỗi tập phải **qua được bộ kiểm định** [`k4_plot_twist_and_blocking_engine.py`](scripts/k4_plot_twist_and_blocking_engine.py) trước khi đem lên Google Flow.

Phối hợp bắt buộc với:
- `phim-ai-flow-prompt`: cách viết prompt Flow (IMAGE XUẤT HIỆN, CHỐT KHÔNG GIAN, Zero chữ/logo).
- `htpm-k6-master-producer` / quy tắc lưu trữ HTPM trong `GEMINI.md`: tên `YYMMDD HTPM <tên tiếng Việt> final.mp4`, lưu phẳng vào thư mục ngày, khóa ảnh `SP_*_CUTOUT.png`.
- `video-qc-auditor`: nghiệm thu cuối trước khi bàn giao.

---

## 1. Cấu trúc 5 hồi kịch tính (bắt buộc đủ, đúng thứ tự)

| Hồi | Tên | Thời lượng gợi ý (tập 40–75s) | Nhiệm vụ |
| :-- | :-- | :-- | :-- |
| **1** | Hook & mồi xung đột | 3–8s | Câu thoại chạm nỗi đau trong **3s đầu** (chê bai, so sánh, buộc tội). Mở bằng 1 shot **WS** xác lập phòng + vị trí từng người. |
| **2** | Gài bẫy / giấu đồ | 8–15s | Kẻ xấu ra tay **trước mắt khán giả** (khán giả biết trước nhân vật, tạo ức chế). Phải thấy rõ: bước tới chỗ giấu → giấu → rời đi. Có 1 nhân chứng thoáng nhìn thấy. |
| **3** | Leo thang oan ức & chỉ điểm | 10–18s | Người lớn phát hiện mất đồ, buộc tội nhầm người hiền. Nhân chứng **chỉ điểm** (nói nhỏ, ra hiệu, đưa điện thoại có camera…). |
| **4** | Bắt quả tang tại trận (Plot Twist) | 8–15s | Người được chỉ điểm **bước/chạy tới tận chỗ giấu**, kẻ xấu **đang có mặt và đang cầm tang vật** → bắt quả tang → **thu hồi tang vật**. |
| **5** | Hóa giải + bài học + sản phẩm | 6–12s | Xin lỗi, ôm, bài học gia đình. **Chỉ ở hồi này** mới lồng ghép sản phẩm thật (trao tay, cầm xem nhãn), nằm sau mốc **70% thời lượng**, có `SKU_REF`. |

Không lặp lại cùng một nỗi đau ở 2 hồi liên tiếp; mỗi hồi phải đẩy cảm xúc lên một nấc. Kết phim bằng 1 câu thoại ấm, không thuyết giảng dài.

## 2. Logic Nhân Quả Vật Lý 100% (0% nhảy cóc)

Chuỗi sự kiện của mọi tang vật (`PR-x`) bắt buộc:

```mermaid
flowchart LR
  A["move: kẻ xấu bước tới chỗ giấu"] --> B["hide: giấu tang vật"]
  B --> C["discover: nhân chứng nhìn thấy (method cụ thể)"]
  C --> D["tip_off: chỉ điểm (tuỳ chọn)"]
  D --> E["move walk/run: người bắt bước/chạy tới tận nơi"]
  E --> F["catch: kẻ xấu đang có mặt, tay cầm tang vật"]
  F --> G["recover: thu hồi tang vật tại chỗ"]
```

Luật cứng (engine báo lỗi nếu vi phạm):
- **Không dịch chuyển tức thời**: ai giấu/bắt/thu hồi ở đâu thì phải có sự kiện `move` (`walk`/`run` — bước/chạy) đưa họ tới đúng chỗ đó trước (`CAUSAL_TELEPORT_HIDE`, `CAUSAL_CATCH_NOT_AT_LOCATION`).
- **Không biết thì không bắt được**: người bắt phải tự `discover` hoặc được `tip_off` (`CAUSAL_CATCH_WITHOUT_KNOWLEDGE`). `discover` phải có `method` nhìn thấy cụ thể (gương, khe cửa, camera điện thoại, mép bìa lòi ra…).
- **Quả tang tại trận**: kẻ xấu phải đang ở chỗ giấu lúc bị bắt — thường là quay lại để tẩu tán (`CAUSAL_NOT_RED_HANDED`).
- **Khép chuỗi**: tang vật nào bị giấu phải được thu hồi trước khi hết phim (`CAUSAL_CHAIN_INCOMPLETE`), trừ khi đánh dấu `decoy: true` (đồ đánh lạc hướng).
- Mọi thay đổi trái/phải của nhân vật trong một shot phải có hành động di chuyển (`POSITION_JUMP`).

## 3. Ngôn ngữ máy: 25–35% Cảnh Toàn / Trung-Toàn

- Dòng K4 nhiều người trong một phòng → **bắt buộc 25–35% số shot là `WS`/`MLS`** (tính cả `EWS`/`LS`) để khán giả luôn biết ai đứng đâu. Phần còn lại là `MS`/`MCU`/`CU`/`ECU` cho biểu cảm, bàn tay, tang vật.
- Shot đầu tiên của tập và shot đầu tiên mỗi khi vào **bối cảnh mới** nên là `WS`/`MLS` xác lập.
- Cú bắt quả tang (Hồi 4) nên quay **WS** để thấy cả người bắt, kẻ xấu, tang vật và nhân chứng trong cùng khung; sau đó **CU** bàn tay giật lại tang vật.
- Nhịp sóng: không quá 3 shot liên tiếp cùng thời lượng; mỗi clip Flow 1–15s, cân `seconds` vừa khít nhu cầu.

## 4. Trục 180° & hướng nhìn

- Mỗi bối cảnh (`BO-x`) có một trục; khai báo `camera_side: "A"` cho cả chuỗi shot. Đổi sang `"B"` chỉ hợp lệ khi shot đó là `WS`/`MLS` có `axis_reset: true` (tái xác lập) hoặc `camera_crosses_line_on_screen: true` (máy đi qua trục ngay trên hình). Khi đó vị trí trái/phải được kỳ vọng đảo gương.
- Giữa 2 shot liền nhau cùng bối cảnh: nhân vật kết thúc bên nào thì shot sau bắt đầu bên đó (`SCREEN_DIRECTION_FLIP`).
- Quy ước vai mặc định: **Mẹ chồng bên trái – Nàng dâu bên phải – Em chồng/kẻ xấu ở giữa hoặc sau lưng mẹ**. Ghi vào `CHỐT KHÔNG GIAN & VỊ TRÍ` của mọi prompt.

## 5. Mặt bàn trống — 0% hộp giả

- Cảnh có **2–3 diễn viên trở lên**: `table_props` phải rỗng. Flow rất hay tự vẽ hộp/lọ/chai không nhãn → prompt luôn có câu *"Mặt bàn trống hoàn toàn, không hộp, lọ hay chai."* (`FAKE_BOX`, `TABLE_NOT_EMPTY`).
- Tang vật cốt truyện (`PR-x`) khai báo ở `props`, không đặt bừa trên bàn.
- Cảnh tối đa 3 diễn viên trong khung để Flow không méo mặt.

## 6. Lồng ghép sản phẩm tinh tế cuối phim (`SKU_REF`)

- Khai báo cấp tập: `"sku_ref": "SP_<TEN>_CUTOUT.png"` (+ `sku_ref_path` tới ảnh thật để engine kiểm tồn tại).
- Chỉ **Hồi 5**, sau mốc 70% thời lượng; cảnh sản phẩm có `"product": {"sku_ref": ..., "placement": ...}` khớp đúng SKU của tập (`PRODUCT_TOO_EARLY`, `PRODUCT_SKU_MISSING`, `PRODUCT_SKU_MISMATCH`, `PRODUCT_MISSING_FINALE`).
- Cách lồng: trao bằng hai tay, người nhận xoay mặt nhãn về phía máy 1–1.5s, câu thoại gắn với tình thân ("Con mua cho mẹ uống cho khỏe"), **không đọc công dụng như quảng cáo**, không cam kết chữa bệnh (tuân thủ `pharmaceutical-ad-compliance`).
- Khi tạo video Flow: đính kèm ảnh `SP_*_CUTOUT.png` làm ảnh tham chiếu chế độ **Thành phần** (`videoMode: "reference"`) — 0% hộp trống chữ, 0% nhầm SKU.

## 7. Định dạng & bàn giao

- Mỗi shot tạo **2 lượt Flow độc lập**: `16:9` (lưu thư mục `Ngang\`) và `9:16`; không crop chéo. Không chữ, phụ đề, logo trong prompt.
- Video dọc tuân thủ vùng an toàn TikTok/Reels khi chèn phụ đề hậu kỳ (`safe_zone_9x16.py`).
- Hồ sơ kịch bản + storyboard + báo cáo engine lưu tại `Z:\Drive của tôi\AI_Full_Studio\03_Du_An\<slug>\`.

---

## 8. Engine kiểm định — `scripts/k4_plot_twist_and_blocking_engine.py`

```powershell
$py = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
cd "C:\AI\full studio\.agents\skills\k4-chuyen-trong-nha-director"
& $py -X utf8 scripts\k4_plot_twist_and_blocking_engine.py --self-test                     # in SELF_TEST_OK
& $py -X utf8 scripts\k4_plot_twist_and_blocking_engine.py --write-sample ep.json           # tạo tập mẫu
& $py -X utf8 scripts\k4_plot_twist_and_blocking_engine.py --episode-json ep.json --validate-blocking
& $py -X utf8 scripts\k4_plot_twist_and_blocking_engine.py --episode-json ep.json --out-storyboard storyboard.md
```

- Exit `0` = đạt; exit `1` = còn lỗi (storyboard bị chặn, trừ khi `--force`). `--json-report` để in báo cáo máy đọc.
- Storyboard `.md`/`.json` sinh sẵn các mục `IMAGE XUẤT HIỆN`, `CHỐT KHÔNG GIAN & VỊ TRÍ`, `HÀNH ĐỘNG`, `THOẠI`, `SẢN PHẨM`, `FLOW` để dán vào Flow.
- Tập mẫu đạt chuẩn: [`examples/sample_k4_episode.json`](examples/sample_k4_episode.json) → [`examples/sample_k4_storyboard.md`](examples/sample_k4_storyboard.md).

### Lược đồ JSON tập phim

```json
{
  "title": "...", "episode_id": "K4_EP_..", "sku_ref": "SP_<TEN>_CUTOUT.png", "sku_ref_path": "(tuỳ chọn)",
  "cast": {"CH-1": {"role": "Mẹ chồng"}, "BO-1": {"role": "Phòng khách"}, "PR-1": {"role": "Sổ tiết kiệm"}},
  "initial_locations": {"CH-1": "phòng khách"},
  "scenes": [{
    "id": "K4_S01", "act": 1, "setting": "BO-1", "camera_side": "A", "shot_size": "WS", "duration_s": 4,
    "characters": ["CH-1", "CH-2"],
    "start_positions": {"CH-1": {"side": "left", "place": "ngồi sofa"}},
    "end_positions":   {"CH-1": {"side": "left", "place": "ngồi sofa"}},
    "table_props": [], "props": ["PR-1"],
    "events": [
      {"type": "move", "actor": "CH-3", "to": "tủ bếp", "mode": "walk|run"},
      {"type": "hide", "actor": "CH-3", "item": "PR-1", "location": "tủ bếp"},
      {"type": "discover", "actor": "CH-2", "item": "PR-1", "method": "thấy qua khe cửa"},
      {"type": "tip_off", "actor": "CH-2", "to": "CH-1", "item": "PR-1"},
      {"type": "catch", "actor": "CH-1", "target": "CH-3", "item": "PR-1"},
      {"type": "recover", "actor": "CH-1", "item": "PR-1"}
    ],
    "product": {"sku_ref": "SP_<TEN>_CUTOUT.png", "placement": "trao bằng hai tay"},
    "axis_reset": false, "dialogue": [{"speaker": "CH-1", "text": "..."}]
  }]
}
```

## 9. Checklist trước khi tạo video

- [ ] Engine `--validate-blocking` exit `0`, không còn lỗi `CAUSAL_*`, `AXIS_*`, `FAKE_BOX`, `PRODUCT_*`.
- [ ] Hook trong 3s đầu; WS/MLS 25–35%; mỗi bối cảnh mới có shot xác lập.
- [ ] Mọi cảnh 2–3 diễn viên: mặt bàn trống; sản phẩm chỉ ở Hồi 5 với ảnh `SP_*_CUTOUT.png` thật.
- [ ] Đủ 2 lượt Flow `16:9` + `9:16`, chế độ Thành phần, giữ nguyên mặt/tóc/trang phục theo ảnh tham chiếu.
- [ ] Chạy `video-qc-auditor` trước khi bàn giao.

---

## Công Cụ V15 — Chuẩn Hóa Khẩu Ngữ Gia Đình Việt, Xưng Hô & Đếm Âm Tiết Khớp Giây AI

Trước khi đưa kịch bản K4 vào `k4_plot_twist_and_blocking_engine.py` và Google Flow, chạy bộ công cụ chuẩn V15 [`scripts/vietnamese_family_dialogue_naturalizer.py`](scripts/vietnamese_family_dialogue_naturalizer.py) (Python 3.11 UTF-8, thư viện chuẩn) để đánh bóng thoại đời thực và căn nhịp Lip-Sync AI chuẩn từng âm tiết:

### 4 Tầng Kiểm Định & Chuẩn Hóa V15
1. **Khử thoại dịch máy / sách vở kiểu AI (`--dialect bac|nam`)**:
   - Tự động phát hiện và chuyển hóa hơn 35 mẫu thoại cứng/dịch máy/văn hành chính/thuyết giảng (VD: *"Tôi cảm thấy vô cùng thất vọng về hành vi của cô"* → *"Mẹ thất vọng về con quá rồi đấy"* bản Bắc / *"Mẹ thất vọng về con quá rồi đó"* bản Nam; chặn cụm *"vui lòng"*, *"một sự hiểu lầm đáng tiếc"*, *"một cách rõ ràng"*, câu thuyết giảng sáo rỗng và câu quảng cáo vi phạm `AI_AD_MEDICAL_CLAIM` ở Hồi 5).
   - Chấm điểm tự nhiên trước/sau (`naturalness_score_before` → `naturalness_score_after`), giữ nguyên câu thoại đời thường đã tự nhiên.
2. **Nhất quán đại từ xưng hô hai chiều xuyên suốt tập phim**:
   - Kiểm tra cả 2 chiều cho các cặp vai gia đình Việt (`Mẹ chồng ↔ Con dâu`, `Chị dâu ↔ Em chồng`, `Vợ ↔ Chồng`, `Bố/Mẹ ↔ Con ruột`, `Bà ↔ Cháu`) và tự bỏ qua danh xưng ngôi 3 (như *"chị dâu"* khi em chồng đang thưa với mẹ).
   - **Chặn lỗi nhảy cóc vô cớ (`PRONOUN_UNMOTIVATED_SHIFT`)**: đang xưng `mẹ - con` / `chị - em` / `em - anh` bất ngờ nhảy sang `tôi - cô` / `tôi - anh` khi **không có biến cố cao trào**; chỉ cho phép chuyển thanh ghi lạnh (`PRONOUN_CLIMAX_SHIFT_JUSTIFIED`) khi có cao trào/buộc tội trực diện ở Hồi 3–4 (`climax: true`, sự kiện `catch`, hoặc lời buộc tội khủng hoảng).
   - Chặn trộn lẫn đại từ trong cùng câu (`PRONOUN_MIXED_IN_LINE`), lệch thanh ghi hai chiều (`PRONOUN_BIDIRECTIONAL_ASYMMETRY`), sai vai vế (`PRONOUN_ROLE_VIOLATION`) và trôi đại từ lạnh sang Hồi 5 hóa giải (`PRONOUN_REGISTER_DRIFT_POST_CLIMAX`), kèm tự động khôi phục gợi ý đúng vai.
3. **Đếm chính xác âm tiết tiếng Việt & căn vừa khít cửa sổ clip AI (`3s`, `4s`, `5s`, `8s`, `10s`)**:
   - Đếm chuẩn từng âm tiết tiếng Việt (kể cả số `25`, `50.000`, `2,5`, `100%`, `8h30`, từ mượn `tivi`/`camera`/`cà-phê`, tự bỏ qua chỉ dẫn diễn xuất trong ngoặc `[khóc]`, `(thở dài)`).
   - Tính thời lượng thực tế theo tốc độ `--wpm 155` (âm tiết/phút) + đệm mở miệng (`0.28s`), dấu ngắt trong câu và đệm đóng khẩu hình cuối (`0.37s`) để **0% bị nuốt chữ cuối câu** và **0% nói liến thoắng**:

   | Cửa sổ clip AI | Ngân sách âm tiết an toàn (`@ 155 WPM`) | Công dụng gợi ý |
   | :--: | :--: | :-- |
   | **`3s`** | `1–6` âm tiết | Phản ứng gắt, lời đáp ngắn (*"Thì ra là con!"*) |
   | **`4s`** | `7–8` âm tiết | Câu buộc tội / chỉ điểm gọn |
   | **`5s`** | `9–11` âm tiết | Câu đối thoại tiêu chuẩn 1 ý trọn vẹn |
   | **`8s`** | `12–18` âm tiết | Câu cảm xúc 2 mệnh đề có nhịp nghỉ phẩy |
   | **`10s`** | `19–23` âm tiết | Đoạn cao trào / hóa giải trọn ý (dài hơn tự động tách nhiều clip AI tại ranh giới câu/mệnh đề) |

4. **Khóa cứng `"mặt bàn trống gọn gàng"`**:
   - Mọi cảnh đối thoại `>= 2` nhân vật **không có `SKU_REF`** tự động gắn khóa `table_surface_lock = "mặt bàn trống gọn gàng"` và `prompt_table_lock`, đồng thời lọc sạch đạo cụ/hộp giả khỏi `table_props` (giữ nguyên tang vật cốt truyện `PR-x` và bảo toàn sản phẩm thật `SP_*_CUTOUT.png` ở Hồi 5).

### Lệnh Chạy Nhanh (PowerShell)

```powershell
$py = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
cd "C:\AI\full studio\.agents\skills\k4-chuyen-trong-nha-director"

# 1. Tự kiểm định nội bộ (22 test cases -> in SELF_TEST_OK)
& $py -X utf8 scripts\vietnamese_family_dialogue_naturalizer.py --self-test

# 2. Chuẩn hóa thoại, xưng hô, nhịp Lip-Sync & khóa mặt bàn trống gọn gàng
& $py -X utf8 scripts\vietnamese_family_dialogue_naturalizer.py `
    --script-json examples\sample_k4_episode.json `
    --dialect bac --wpm 155 `
    --out-polished-json polished_ep.json

# 3. Đưa bản đã chuẩn hóa V15 qua Engine kiểm định blocking & xuất storyboard Flow
& $py -X utf8 scripts\k4_plot_twist_and_blocking_engine.py `
    --episode-json polished_ep.json --validate-blocking --out-storyboard storyboard_v15.md
```

- Thêm `--dialect nam` cho tập phim bối cảnh miền Nam; thêm `--strict` nếu muốn chặn pipeline (`exit 1`) khi còn lỗi xưng hô hoặc câu quảng cáo cấm; thêm `--json-report` để xuất báo cáo JSON tự động hóa.

---

## Công Cụ V19 — Sổ Cái Theo Dõi Vị Trí Đạo Cụ & Tang Vật Xuyên Suốt Tập Phim K4

Sau khi chạy bước chuẩn hóa thoại V15 và kiểm định blocking V12, chạy tiếp sổ cái V19 [`scripts/k4_prop_and_evidence_tracking_ledger.py`](scripts/k4_prop_and_evidence_tracking_ledger.py) (Python 3.11 UTF-8, thuần thư viện chuẩn) để khóa chặt tính liên tục vật lý của mọi đạo cụ/tang vật (`PR-x`) và sản phẩm (`SKU_REF`) qua từng cảnh trước khi render Google Flow:

### 4 Lớp Kiểm Định Vật Lý & Bàn Giao V19
1. **Nhật ký quyền cầm nắm & vị trí từng cảnh (`custody_timeline` & `scene_ledger`)**:
   - Ghi vết từng khung cảnh: **ai đang cầm** (`who_holds_what` / `holder`), **đang giấu ở đâu** (`hidden_stash`), **ai đã phát hiện / được chỉ điểm** (`knowers`), **bắt quả tang tại cảnh nào** (`caught_scene`) và **thu hồi lúc mấy giây** (`recovered_at_s`).
   - Tự động di chuyển vị trí vật lý của đạo cụ đi kèm theo nhân vật khi nhân vật thực hiện `move` (`walk`/`run`) trong lúc đang cầm trên tay (`pickup` / `take` / `handover` / `recover`).
2. **Chặn lỗi biến mất, dịch chuyển tức thời & lộ tang vật đang giấu**:
   - **`PROP_VANISHED`**: chặn lỗi đạo cụ đang cầm trên tay hoặc đặt lộ thiên trên bàn ở cảnh trước đột ngột biến mất ở cảnh sau hoặc bỏ lửng tới hết phim mà không có sự kiện `place`/`hide`/`handover`/`recover`/`store`.
   - **`PROP_TELEPORT` & `PROP_CUSTODY_CONFLICT`**: chặn lỗi đạo cụ từ phòng này tự nhảy sang phòng khác (hoặc nhảy từ tay người này sang tay người kia) không qua di chuyển/giao nhận vật lý.
   - **`PROP_VISIBLE_WHILE_HIDDEN`**: chặn lỗi tang vật đang giấu kín trong tủ/ngăn kéo nhưng lại xuất hiện trong khung hình mà chưa có hành động mở/rút/phát hiện/bắt quả tang.
3. **Chặn tuyệt đối hộp trắng không nhãn (`WHITE_BOX_NO_SKU`) & khóa `SP_*_CUTOUT.png`**:
   - Quét sạch cụm từ dễ khiến Flow tự vẽ hộp giả (`hộp trắng`, `hộp trơn`, `hộp không nhãn`, `white box`, `blank box`, `unlabeled box`, `table_props` chứa hộp/lọ/chai) nếu không gắn đúng `SP_<TEN>_CUTOUT.png`.
   - Bắt buộc sản phẩm chỉ xuất hiện tại **Hồi 5 (>= 70% thời lượng)** và khớp đúng `sku_ref` của tập.
4. **Tuân thủ chuẩn Studio V19 (An Vượng `0% Bling`, 5 Vùng Đen Cấm `9:16` & Tên Bàn Giao)**:
   - Tự động chặn hiệu ứng `Bling/Glitter/Kim tuyến` (`AVPM_BLING_FORBIDDEN`) nếu tập phim thuộc nhãn hàng `AVPM`.
   - Kiểm tra tọa độ mọi lớp chữ/callout `9:16` (`1080×1920`) nằm trọn trong Vùng Trắng An Toàn **`X=54..884, Y=250..1545`** (`SAFEZONE_9X16_*`).
   - Xuất sẵn đường dẫn bàn giao chuẩn **`<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`** (dọc `9:16`) và **`Ngang\<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`** (ngang `16:9`).

### Lệnh Chạy Nhanh (PowerShell)

```powershell
$py = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
cd "C:\AI\full studio\.agents\skills\k4-chuyen-trong-nha-director"

# 1. Tự kiểm định nội bộ (18 test cases -> in SELF_TEST_OK)
& $py -X utf8 scripts\k4_prop_and_evidence_tracking_ledger.py --self-test

# 2. Lập sổ cái theo dõi đạo cụ & tang vật cho tập phim K4 (xuất JSON + Markdown)
& $py -X utf8 scripts\k4_prop_and_evidence_tracking_ledger.py `
    --episode-json examples\sample_k4_episode.json `
    --date-yymmdd 261129 `
    --out-ledger-json ledger_out.json `
    --out-markdown ledger_out.md
```

- Exit `0` = sổ cái sạch lỗi vật lý; exit `1` = phát hiện lỗi biến mất, dịch chuyển tức thời, hộp trắng thiếu `SKU_REF` hoặc vi phạm `AVPM`/`9:16` (thêm `--strict` để chặn cả cảnh báo, `--json-report` để in sổ cái JSON ra `stdout`).

---

## Công Cụ V23 — Căn Nhịp Cao Trào Lật Kèo Hồi 4 & Hóa Giải Hồi 5 (`24fps`)

Sau bước chuẩn hóa thoại V15, kiểm định blocking V12 và lập sổ cái đạo cụ V19, chạy bộ căn nhịp V23 [`scripts/k4_climax_reversal_beat_timer.py`](scripts/k4_climax_reversal_beat_timer.py) (Python 3.11 UTF-8, thuần thư viện chuẩn) để khóa nhịp khung hình (`--fps 24`) cho cao trào **Lật Kèo Hồi 4** và **Hóa Giải Hồi 5**:

### 4 Lớp Kiểm Định & Căn Nhịp V23
1. **Nhịp đan xen Lật Kèo Hồi 4 (`climax_reversal_analysis`)**:
   - Bắt buộc đan xen nhịp cắt giữa **cảnh Toàn `WS`/`MLS` có di chuyển bắt quả tang vật lý (`move walk/run` + `catch`)** và **cảnh cận mặt sững sờ / thu hồi tang vật (`CU`/`ECU`/`MCU`)**.
   - Chặn lỗi thiếu cảnh cận sững sờ (`ACT4_MISSING_STUNNED_CLOSEUP`), thiếu cảnh Toàn bắt quả tang (`ACT4_MISSING_WIDE_PHYSICAL_CATCH`), bắt quả tang không qua di chuyển vật lý (`ACT4_CATCH_WITHOUT_PHYSICAL_MOVE`) hoặc nhồi `>= 3` shot cùng cỡ liên tiếp không đan xen (`ACT4_CLOSEUP_STREAK_NO_INTERCUT`, `ACT4_WIDE_STREAK_NO_INTERCUT`).
   - Gắn mốc `audio_sfx_cues` chuẩn frame (`0ms` trúng cú bắt quả tang, `-110ms` gió lướt chuyển cỡ cảnh).
2. **Tỷ lệ Cảnh Toàn `25%–35%` & Nhịp Sóng toàn tập**:
   - Khóa tỷ lệ `WS`/`MLS`/`EWS`/`LS` trong khoảng **`25%–35%`** tổng số cảnh (`WS_MLS_RATIO_OUT_OF_RANGE`), quy đổi chính xác `start_frame`, `end_frame`, `duration_frames` và timecode `HH:MM:SS:FF` theo `--fps`.
3. **Hóa Giải Hồi 5 & Khóa Sản Phẩm Sau Mốc `70%` Có `SKU_REF`**:
   - Hồi 5 bắt buộc xuất hiện sau Hồi 4 (`ACT_ORDER_INVALID`), có nhịp hạ nhiệt xin lỗi/bài học ấm áp và chặn tuyệt đối câu thoại khẳng định chữa bệnh (`ACT5_MEDICAL_CLAIM_FORBIDDEN`).
   - Mọi cảnh sản phẩm chỉ được xuất hiện trong **Hồi 5 sau mốc `70%` tổng thời lượng** (`PRODUCT_BEFORE_70_PCT`), bắt buộc gắn đúng mã `SP_<TEN>_CUTOUT.png` (`PRODUCT_SKU_MISSING`, `PRODUCT_SKU_FORMAT`, `PRODUCT_SKU_MISMATCH`, `WHITE_BOX_NO_SKU`).
4. **Chuẩn Studio V23 (`AVPM 0% Bling`, 5 Vùng Đen Cấm `9:16` & Tên Bàn Giao)**:
   - Cấm `Bling`/`Glitter`/`Kim tuyến` với nhãn hàng `AVPM` (`AVPM_BLING_FORBIDDEN`).
   - Kiểm định khung chữ/overlay `9:16` nằm trọn Vùng Trắng An Toàn **`X=54..884, Y=250..1545`** (`SAFEZONE_9X16_*`).
   - Kiểm định & xuất quy chuẩn bàn giao **`<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`** (dọc `9:16`) và **`Ngang\<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`** (ngang `16:9`).

### Lệnh Chạy Nhanh (PowerShell)

```powershell
$py = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
cd "C:\AI\full studio\.agents\skills\k4-chuyen-trong-nha-director"

# 1. Tự kiểm định nội bộ (18 test cases -> in SELF_TEST_OK)
& $py -X utf8 scripts\k4_climax_reversal_beat_timer.py --self-test

# 2. Căn nhịp cao trào Hồi 4 & Hóa giải Hồi 5 @ 24fps (xuất JSON lịch nhịp)
& $py -X utf8 scripts\k4_climax_reversal_beat_timer.py `
    --acts-json examples\sample_k4_episode.json `
    --fps 24 `
    --date-yymmdd 261129 `
    --out-timed-json timed_beats.json `
    --out-markdown timed_beats.md
```

- Exit `0` = đạt toàn bộ nhịp Hồi 4–5, tỷ lệ `25%–35% WS/MLS` và khóa `SKU_REF` sau mốc `70%`; exit `1` = còn lỗi nhịp, lỗi đan xen, sản phẩm sớm trước `70%` hoặc vi phạm `AVPM`/`9:16`/`Ngang\` (thêm `--strict` để chặn cả cảnh báo, `--json-report` để in JSON ra `stdout`).

---

## Công Cụ V27 — Biên Kịch Hồi 5 Hóa Giải Tình Thân & Đưa Quà Sức Khỏe Tinh Tế

Sau khi chốt mạch bắt quả tang và thu hồi tang vật ở Hồi 4 (hoặc có bản nhịp V23), chạy bộ biên kịch & kiểm định V27 [`scripts/k4_family_moral_resolution_and_cta_weaver.py`](scripts/k4_family_moral_resolution_and_cta_weaver.py) (Python 3.11 UTF-8, thuần thư viện chuẩn) để dệt **Hồi 5 — Hóa Giải Tình Thân & Đưa Quà Sức Khỏe Tinh Tế** mà không làm sụp cảm xúc gia đình hay sặc mùi quảng cáo cứng:

### 4 Lớp Biên Kịch & Kiểm Định V27
1. **Tách nhịp Hóa giải trước — Sản phẩm chỉ mở sau mốc `>= 70%` tổng thời lượng**:
   - Đọc linh hoạt `--act4-summary-json` (Summary JSON, `timed_beats.json` từ V23, hoặc Tập K4 JSON Hồi 1..4) cùng `--total-duration-sec` (mặc định `45s`).
   - Dành beat mở đầu Hồi 5 cho **Hối lỗi & Ôm hóa giải** (`table_props: []`, khóa `"mặt bàn trống gọn gàng"`, `0%` sản phẩm).
   - Mọi beat **Trao quà sức khỏe (`ACT5_PRODUCT_GIFT_REVEAL`)** & **Kết ấm áp (`ACT5_WARM_MORAL_CLOSE_CTA`)** bắt buộc khởi phát ở frame/giây **`>= 70%` tổng thời lượng** (`PRODUCT_BEFORE_70_PCT`). Khi ghép cùng Hồi 1..4 (`combined_episode`), tự cân cỡ cảnh để giữ `25%–35% WS/MLS` toàn tập.
2. **Lời thoại tình thân ấm áp, căn âm tiết Lip-Sync & chặn quảng cáo cứng**:
   - Sinh thoại khẩu ngữ tự nhiên theo vùng miền (`--dialect bac|nam`) bám vai vế Hồi 4 (`elder`, `victim`, `culprit`) và căn khớp âm tiết Lip-Sync (`--wpm 155`, `0%` nuốt chữ cuối câu).
   - Chặn tuyệt đối thoại bán hàng thô (`ACT5_HARD_SELL_AD_FORBIDDEN`: *"mua ngay"*, *"chốt đơn"*, *"giảm giá %"*, *"giỏ hàng vàng"*, *"thành phần gồm"*), câu cam kết chữa bệnh (`ACT5_MEDICAL_CLAIM_FORBIDDEN`) và văn dịch máy/thuyết giảng sáo rỗng (`ACT5_AI_TRANSLATIONESE_OR_PREACHY`).
3. **Bắt buộc đính kèm `SP_*_CUTOUT.png` trong mảng `refs` (0% hộp trắng giả)**:
   - Chuẩn hóa & khóa chặt mã `--sku` (`SP_<TEN>_CUTOUT.png`) vào cả mảng `refs` cấp tập lẫn `refs` của từng cảnh trao quà (`ACT5_REFS_MISSING_SKU_CUTOUT`), khóa chế độ Flow `videoMode: "reference"` (Thành phần) cho 2 lượt độc lập `9:16` + `16:9` (`Ngang\`).
4. **Tuân thủ chuẩn Studio V27 (`HTPM` / `AVPM`)**:
   - `--brand AVPM` tự động khóa **`0% Bling`**, `0%` kim tuyến/pháo hoa (`AVPM_BLING_FORBIDDEN`).
   - Toàn bộ thẻ nhãn CTA tinh tế `9:16` được kẹp chặt trong Vùng Trắng An Toàn **`X=54..884, Y=250..1545`** (`SAFEZONE_9X16_*`).
   - Xuất sẵn quy chuẩn đặt tên **`<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`** (dọc `9:16`) và **`Ngang\<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`** (ngang `16:9`).

### Lệnh Chạy Nhanh (PowerShell)

```powershell
$py = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
cd "C:\AI\full studio\.agents\skills\k4-chuyen-trong-nha-director"

# 1. Tự kiểm định nội bộ (20 test cases -> in SELF_TEST_OK)
& $py -X utf8 scripts\k4_family_moral_resolution_and_cta_weaver.py --self-test

# 2. Biên kịch Hồi 5 hóa giải tình thân & đưa quà sức khỏe tinh tế (45s)
& $py -X utf8 scripts\k4_family_moral_resolution_and_cta_weaver.py `
    --act4-summary-json examples\sample_k4_episode.json `
    --sku SP_HTPM_SAMPLE_CUTOUT.png `
    --brand HTPM `
    --total-duration-sec 45 `
    --date-yymmdd 261129 `
    --out-act5-json act5_out.json `
    --out-markdown act5_out.md
```

- Thêm `--dialect nam` cho kịch bản miền Nam, `--brand AVPM` để khóa `0% Bling` cho An Vượng Pharma, `--validate-only` để kiểm định lại tệp Hồi 5 JSON có sẵn (`exit 0` = đạt chuẩn V27; `exit 1` = còn lỗi quảng cáo cứng, sản phẩm sớm trước `70%`, thiếu `SP_*_CUTOUT.png` trong `refs` hoặc vi phạm `AVPM`/`9:16`/`Ngang\`).

---

## Công Cụ V32 — Trạm Kiểm Định Leo Thang Xung Đột Gia Đình, Nhân Quả Vật Lý & Liên Tục Đạo Cụ K4

Trước khi đẩy trọn bộ kịch bản & prompt K4 (*Chuyện Trong Nhà / Mẹ Chồng Nàng Dâu — HTPM / AVPM*) lên Google Flow, chạy trạm kiểm định tổng lực V32 [`scripts/k4_family_conflict_escalation_and_prop_continuity_auditor.py`](scripts/k4_family_conflict_escalation_and_prop_continuity_auditor.py) (Python 3.11 UTF-8, thuần thư viện chuẩn) để rà soát đồng thời cả **7 cổng kiểm định** và xuất kết luận `PASS`/`FAIL` dạng JSON (`--out-verdict-json`):

### 7 Cổng Kiểm Định Bắt Buộc V32
1. **Leo thang xung đột 5 Hồi (`conflict_escalation`)**:
   - Đủ 5 hồi đúng thứ tự, có Hook xung đột trong **3 giây đầu** (`ESCALATION_HOOK_MISSING_3S`), kiểm chứng đường cong căng thẳng leo tới đỉnh Hồi 4 (`ESCALATION_CONFLICT_PLATEAU_OR_DROP`) trước khi hóa giải ở Hồi 5.
2. **Chuỗi hành động nhân quả vật lý khép kín (`physical_causal_chain`)**:
   - Khóa đủ 4 mắt xích vật lý cho từng tang vật `PR-x`: **`giấu đồ (hide)` → `phát hiện (discover + method cụ thể)` [→ `chỉ điểm (tip_off)`] → `bước/chạy qua đối chất (move walk/run tới tận nơi + confront/catch tại trận)` → `thu hồi (recover)`**.
   - Chặn dịch chuyển tức thời (`CAUSAL_TELEPORT_HIDE`, `CAUSAL_CONFRONT_NOT_AT_LOCATION`, `CAUSAL_CONFRONT_MISSING_PHYSICAL_MOVE`), chặn biết trước không qua phát hiện (`CAUSAL_CATCH_WITHOUT_KNOWLEDGE`), chặn bắt nguội không tại trận (`CAUSAL_NOT_RED_HANDED`) và chặn prompt nhảy cóc (`PROMPT_CAUSAL_LEAP_FORBIDDEN`).
3. **Liên tục đạo cụ & tang vật xuyên suốt (`prop_continuity`)**:
   - Dựng sổ cái `holder`, `location`, `status` qua từng cảnh; chặn đạo cụ tự biến mất (`PROP_VANISHED`), tự nhảy phòng (`PROP_TELEPORT`), tranh chấp cầm nắm (`PROP_CUSTODY_CONFLICT`) hoặc tang vật đang giấu kín nhưng lộ diện sớm (`PROP_VISIBLE_WHILE_HIDDEN`).
4. **Tỷ lệ `25%–35%` cảnh Toàn `WS`/`MLS` & Nhịp Sóng (`wide_shot_ratio`)**:
   - Khóa tỷ lệ cảnh Toàn/Trung-Toàn trong đúng dải **`25.0%–35.0%`** (`WS_MLS_RATIO_TOO_LOW` / `WS_MLS_RATIO_TOO_HIGH`), kiểm giới hạn `1–15s` của Flow và Wave Pacing.
5. **Giữ Trục 180° & Hướng Nhìn (`axis_180`)**:
   - Chặn nhảy trục 180° (`AXIS_JUMP_180`) khi đổi `camera_side` cùng bối cảnh không có `axis_reset` trên cảnh Toàn `WS`/`MLS` hoặc `camera_crosses_line_on_screen`; chặn `POSITION_JUMP`, `SCREEN_DIRECTION_FLIP` và lệch hướng nhìn (`EYELINE_MISMATCH_180`).
6. **Mặt bàn sạch `0%` hộp trắng giả khi thiếu `SKU_REF` trong `refs` (`clean_table_and_sku_refs`)**:
   - Quét cả `table_props`, `props` lẫn `prompt`/`flow_prompt`/`action`: cảnh nào thiếu `SP_<TEN>_CUTOUT.png` trong `refs` tuyệt đối **0% hộp trắng/hộp trơn/lọ giả** (`FAKE_WHITE_BOX_NO_SKU_REF`, loại trừ thông minh mệnh đề phủ định *"không hộp trắng giả"* để không báo nhầm) và bắt buộc mặt bàn trống cho cảnh `>= 2` diễn viên (`TABLE_NOT_EMPTY_MULTI_ACTOR`).
   - Mọi cảnh có sản phẩm phải nằm ở **Hồi 5 sau mốc `>= 70%` thời lượng** (`PRODUCT_WRONG_ACT`, `PRODUCT_BEFORE_70_PCT`) và đính kèm chính xác `SP_<TEN>_CUTOUT.png` trong mảng `refs` (`SKU_REF_MISSING_IN_REFS`, khóa `videoMode: "reference"`).
7. **Chuẩn Studio V32 (`studio_v32_compliance`)**:
   - Khóa **`0% Bling`** cho An Vượng Pharma (`AVPM_BLING_FORBIDDEN`).
   - Khóa 5 Vùng Đen Cấm `9:16` (`1080×1920`, Vùng Trắng **`X=54..884, Y=250..1545`**).
   - Chuẩn đặt tên bàn giao **`<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`** (dọc `9:16`) và **`Ngang\<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`** (ngang `16:9`).

### Lệnh Chạy Nhanh (PowerShell)

```powershell
$py = "C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
cd "C:\AI\full studio\.agents\skills\k4-chuyen-trong-nha-director"

# 1. Tự kiểm định nội bộ (22 test cases -> in SELF_TEST_OK)
& $py -X utf8 scripts\k4_family_conflict_escalation_and_prop_continuity_auditor.py --self-test

# 2. Xuất kịch bản mẫu chuẩn V32 để tham khảo lược đồ (có sẵn refs & delivery_files)
& $py -X utf8 scripts\k4_family_conflict_escalation_and_prop_continuity_auditor.py --write-sample sample_v32.json

# 3. Kiểm định kịch bản & prompt K4, xuất biên bản kết luận JSON + Markdown
& $py -X utf8 scripts\k4_family_conflict_escalation_and_prop_continuity_auditor.py `
    --scenes-json sample_v32.json `
    --out-verdict-json verdict_v32.json `
    --out-markdown verdict_v32.md
```

- Chấp nhận đầu vào `--scenes-json` linh hoạt (Episode JSON chuẩn K4, bản ghép V27 `combined_episode`, hoặc mảng JSON `[...]` các cảnh thuần). Exit `0` = `PASS`; exit `1` = `FAIL` (thêm `--strict` để chặn cả cảnh báo, `--brand AVPM` để khóa `0% Bling`, `--json-report` để in toàn bộ JSON kết luận ra `stdout`).
