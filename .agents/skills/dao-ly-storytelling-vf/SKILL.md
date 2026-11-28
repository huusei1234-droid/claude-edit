---
name: dao-ly-storytelling-vf
description: >-
  Quy chuẩn V7 Tối Thượng dựng video Storytelling, Đạo lý, Chiêm nghiệm và Chữa lành
  (9:16 1080×1920 @ 30fps và bản 16:9 Ngang) kết hợp trọn bộ hệ thống lệnh `vf` (`edit/`),
  Voice Studio (`localhost:3900`) và Infinity Studio / Google Flow. Đúc kết nhịp thở cảm xúc
  5 khung hình (0.167s), luật đan xen cỡ cảnh `T / Tr / C` (giữ 25–35% cảnh Toàn mở không
  gian, 0% jump-cut cùng cỡ liền kề), công cụ lập EDL tự động `dao_ly_shot_cadence_planner.py`,
  đo `non-speech RMS > -38 dBFS` chống đè chồng nhạc nền, khóa cứng 5 Vùng Đen Cấm `9:16`
  cho phụ đề và tăng tốc mã hóa GPU NVIDIA `h264_nvenc`.
---

# Storytelling, Đạo Lý & Chữa Lành × Hệ Thống `vf` — Chuẩn V7 Tối Thượng

Bộ kỹ năng thứ 46 chuyên dụng cho dòng video **Storytelling đời thường, Series Đạo lý, Triết lý sống và Chữa lành** trên nền 3 mắt xích Full Studio: **Voice Studio (`:3900`) → Infinity Studio / Google Flow (`:17371`) → Hệ thống dựng `vf` (`C:\AI\full studio\edit\`)**.

> **Triết lý đạo diễn cốt lõi**: Dòng Storytelling / Đạo lý không thắng bằng cắt giật dồn dập hay hiệu ứng chói mắt. Nó thắng bằng **nhịp thở giọng đọc sạch không thừa hơi**, **chuyển động thị giác trầm tĩnh có không gian thở (`25–35%` cảnh Toàn `T`)**, **chuyển cỡ cảnh mượt `T → Tr → C → Tr → T` không bao giờ jump-cut**, và **âm thanh trong sạch không đè chồng nhạc nền**.

---

## 1. Kiến Trúc 3 Mắt Xích & Định Dạng Chuẩn

| Mắt xích | Thành phần | Thiết lập chuẩn Storytelling / Đạo lý V7 |
| :--- | :--- | :--- |
| **1. Giọng đọc & Mốc chữ** | `voice-studio/` (`http://127.0.0.1:3900/v1`) | `omnivoice` (profile Đạo lý `70afd348` hoặc giọng trầm ấm đã duyệt) + `whisper` lấy mốc từng chữ (`words=True`), xuất `44100 Hz mono`, cắt sạch âm thừa đầu đoạn (`0.1–0.2s`). |
| **2. Hình ảnh & Video AI** | `canvas/` (Infinity Studio `:17371` + Google Flow trên Brave `:9333`) | Ảnh `flow::flow-nano-banana-pro` (`9:16` riêng và `16:9` riêng nếu xuất đa nền tảng); video `flow::flow-omni-1.2-flash` chế độ **Thành phần (`videoMode: "reference"`)**, dài `6s / 8s / 10s` theo độ dài câu; **xếp mỗi tập 1 cột dọc riêng** (`ep.py layout N X0`, cách nhau `+2000px`). |
| **3. Dựng & Đóng gói** | `edit/` (`python -X utf8 -m vf <lệnh>`, App Web `:5180`) | File nguồn sự thật duy nhất `projects/<slug>/project.json`, `canvas: {"w": 1080, "h": 1920}`, `fps: 30`, chạy `vf check` sau **MỌI** lần sửa, render GPU `h264_nvenc` và xuất nháp CapCut khi cần. |

- **Độ dài chuẩn**: `60–115 giây` (12–16 cảnh) cho tập Đạo lý / Chữa lành dọc `9:16`; hoặc `35–60 giây` (8–12 cảnh) cho trích đoạn chiêm nghiệm ngắn.
- **Đóng gói 2 định dạng độc lập**: Bản dọc `9:16` (`1080×1920`) lưu ở thư mục chính của kênh/khách hàng; bản ngang `16:9` (`1920×1080`) tạo riêng và lưu vào thư mục con `Ngang\`.

---

## 2. Quy Tắc Nhịp Thở Cảm Xúc & Xử Lý Lời Thoại (Emotional Breath Pacing)

### 2.1 Cấu trúc 4 nhịp kể chuyện chữa lành
1. **Mở không gian & Câu tóm Hook (`0 – 4.5s`)**: Một câu mở bình tĩnh gợi tò mò hoặc đồng cảm (`"Có ba việc nhỏ trong nhà..."`, `"Đừng đợi đến khi mệt rã rời mới học cách buông..."`). Luôn đi kèm cảnh **Toàn (`T`)** mở bối cảnh.
2. **Triển khai lát cắt / Mục đánh số (`Một – ...`, `Hai – ...`, `Ba – ...`)**: Mỗi mục 1–2 câu ngắn giàu hình ảnh đời thường hoặc dữ liệu đã kiểm chứng; chuyển cỡ cảnh từ `Tr` vào `C` ở chi tiết chạm cảm xúc.
3. **Điểm lắng chiêm nghiệm (Climax / Turning Point)**: Câu đúc kết sâu nhất của tập — cắt sang cảnh **Cận (`C`)** (đôi mắt, bàn tay, tách trà, ánh sáng qua cửa sổ) để giữ người xem trong im lặng đầy cảm xúc.
4. **Mở thở & Lời chốt hành động (`Outro`, `4 – 6s` cuối)**: Mở lại cảnh **Toàn (`T`)** bình an, kết bằng 1 câu ngắn dễ làm ngay (`"Chọn một việc, và làm ngay hôm nay."`). **Tuyệt đối không đọc câu `"Nguồn..."` vào voice** (chỉ ghi nguồn ở mô tả bài đăng).

### 2.2 Nhịp nghỉ chuẩn 5 khung hình (`0.167s` @ `30fps`)
- **Cắt sạch hơi thở & khoảng lặng thừa (`0.3 – 1.1s`)** ở từng câu thoại; không chèn khoảng nghỉ cứng `0.5s` gây rời rạc.
- **Khoảng nghỉ chuẩn giữa các câu thường và trước mục liệt kê (`Một:`, `Hai:`, `Ba:`)**: **`5 khung hình = 0.167 giây`** (chấp nhận `0.15 – 0.20s`).
- **Nhịp lắng điểm rơi (Emotional Pause)**: Chỉ nới lên **`8–10 khung hình (0.267 – 0.333s)`** ngay trước câu chốt chiêm nghiệm / Outro để lời kết có sức nặng.
- **Cắt âm thừa đầu đoạn VoiceStudio**: VoiceStudio thường chèn tiếng lạ `0.1–0.2s` rồi lặng `0.3–0.5s` ở đầu MỖI câu → bắt buộc tìm điểm cắt năng lượng thấp nhất từng câu, kiểm lại bằng `whisper` (3 chữ đầu không rớt mục `"Một/Hai/Ba"` hay chữ `"nghìn"`), sau đó mới ghép `voice/voice_all.wav` và gắn micro-fade (`fade_in: 33ms`, `fade_out: 67ms`) chống tiếng bụp/tách.

### 2.3 Quy tắc viết lời cho TTS & an toàn ngôn từ
- **TTS vs. Phụ đề**:
  - Trong lời đọc TTS: viết `"Một:"`, `"Hai:"` có dấu hai chấm; năm giữ chữ số (`năm 2021`); phần trăm và số lượng viết bằng chữ (`sáu mươi phần trăm`, `gọi số một một năm`, `hơn bốn nghìn người` — tránh `"nghìn không trăm..."`); thuật ngữ đọc phiên âm (`C O`, `a xít`).
  - Trên phụ đề: tự động chuyển về chữ số gọn (`60%`, `115`, `18.000`, `CO`) và mục đánh số dùng gạch ngang (`Một – ...`, `Hai – ...`).
- **Thay thế từ nhạy cảm** (áp dụng đồng nhất ở lời thoại, prompt ảnh/video và phụ đề):
  - `chết / tử vong` → `mất mạng` / `gặp nạn` / `nguy hiểm đến tính mạng`.
  - `rượu bia` → `đồ uống có cồn`.
  - `tự tử` → `làm hại bản thân` (kèm số `115` / đường dây hỗ trợ với chủ đề sức khỏe tinh thần).
  - **Không đưa trẻ em / bé vào prompt Flow** (dễ bị kẹt/chặn) — thay bằng đồ vật biểu tượng (chốt cửa, áo phao, cửa sổ) hoặc người lớn/người cao tuổi.

---

## 3. Luật Vàng Đan Xen Cỡ Cảnh `T / Tr / C` (Chống Jump-Cut & Mở Không Gian Thở)

Hệ thống `vf` kiểm soát 3 cỡ cảnh chính `SIZES = ('T', 'Tr', 'C')` (và 2 mã miễn xen kẽ `SP` cho đồ họa dựng sẵn, `L` cho logo/thẻ). Với dòng Storytelling / Đạo lý / Chữa lành, **bắt buộc bật `"alternate_sizes": true` trong `project.json`** và tuân thủ 5 nguyên tắc sau:

| Cỡ cảnh | Ký hiệu `vf` | Vai trò cảm xúc | Tỷ lệ bắt buộc | Ví dụ hình ảnh Đạo lý / Chữa lành |
| :--- | :---: | :--- | :---: | :--- |
| **Toàn cảnh (Wide)** | `T` | Mở không gian, tạo khoảng thở thị giác, thiết lập bối cảnh & khép lại bình an | **`25% – 35%`** tổng số cảnh *(bắt buộc)* | Con phố sáng sớm, căn bếp ấm ánh đèn, bầu trời chiều, góc phòng tối giản, cảnh thiên nhiên rộng |
| **Trung cảnh (Medium)** | `Tr` | Nhịp dẫn chuyện, kết nối nhân vật với hành động đời thường, cầu nối mượt giữa `T` và `C` | **`35% – 45%`** | Dáng người ngồi bên cửa sổ, thao tác khóa van/pha trà, hai người ngồi trò chuyện nhẹ |
| **Cận cảnh (Close-up)** | `C` | Điểm rơi cảm xúc, chi tiết ẩn dụ đắt giá, cao trào giác ngộ / cảnh tỉnh | **`25% – 35%`** | Đôi tay đặt lên ngực, làn khói mỏng bay lên, giọt nước rơi, ánh mắt trầm tĩnh, kim đồng hồ |

### 3.1 Quy luật chu kỳ sóng `T → Tr → C → Tr → T`
1. **0% Jump-Cut cùng cỡ cảnh liền kề**: Tuyệt đối không đặt 2 cảnh cùng cỡ cạnh nhau (`T → T`, `Tr → Tr`, `C → C`). Mọi bản EDL đều phải qua kiểm định `jump_cut_violations == []` và `vf check` trả `0` lỗi.
2. **Chu kỳ mẫu chuẩn**: Đi theo đường sóng **`T → Tr → C → Tr → T`** (Mở không gian → Dẫn vào hành động → Chạm điểm rơi cảm xúc → Lùi ra suy ngẫm → Mở không gian thở cho ý mới). Chu kỳ 4 nhịp này tự nhiên giữ cảnh Toàn `T` trong đúng vùng vàng **`25% – 35%`**.
3. **Mở Toàn – Khép Toàn**: Luôn ưu tiên mở đầu tập bằng `T` (định vị không gian) và kết tập bằng `T` (giải tỏa cảm xúc, tạo dư âm chữa lành).
4. **Cắt tương phản có chủ đích (`T → C` hoặc `C → T`)**: Chỉ dùng tại Hook hoặc cao trào thức tỉnh khi cần tạo lực nhấn rõ rệt — vẫn không vi phạm luật lặp cỡ.
5. **Xác minh bằng mắt thật (`vf look`)**: Không gán mù `T / Tr / C` theo tên file. Luôn chạy `python -X utf8 -m vf look <clip> t0 t1` và mở ảnh kiểm tra (lưu ý chép `%TEMP%\vf_look.jpg` ra ngay vì lệnh kế tiếp sẽ ghi đè).

### 3.2 Quy tắc chuyển cảnh, tốc độ clip & chuyển động camera
- **Đổi cảnh đúng đầu câu**: Điểm cắt hình rơi chính xác vào thời điểm bắt đầu câu đầu tiên của cảnh (độ lệch `0.00s`); chỉ dùng J-cut nhẹ `0.10 – 0.20s` ở điểm chuyển chương cảm xúc lớn.
- **Nhịp cắt (Shot Pacing)**: Trung bình **`2.6s – 6.0s/cảnh`** (không ngắn dưới `2.2s` trừ câu Hook; tránh lặp quá 3 cảnh cùng thời lượng).
- **Kẹp tốc độ (`speed`)**: Giữ trong **`0.70× – 1.25×`** (ưu tiên làm chậm mượt `0.75× – 0.95×`). Nếu thoại dài hơn clip nguồn: tách đôi clip thành 2 mảnh lấy đầu/cuối khác nhau hoặc chèn thêm 1 cỡ cảnh xen kẽ, không kéo chậm `< 0.70×`.
- **Cắt khung đầu trắng của AI Flow**: Mọi clip AI tạo từ ảnh tham chiếu bắt buộc đặt **`in: 0.3`** để bỏ khung trắng/khung tĩnh ở giây `0.0`.
- **Chống rung & Zoom vi mô**:
  - Clip quay thật: `shake <= 0.5` (`vf stable` / `vf check`). Clip AI/CGI đưa vào `rules.shake_exempt: ["media/"]`.
  - Cảnh tĩnh / quay thật: áp dụng zoom chậm tâm lý **`zoom: [1.0, 1.05]`** (tối đa `1.06`).
  - Clip AI Flow/Muse (vốn đã có push-in nhẹ): prompt video ghi rõ `camera almost static, slow push-in under 3 percent` và **KHÔNG cộng dồn zoom mạnh** trong `vf` (`zoom: null`).

---

## 4. Kiểm Tra `non-speech RMS > -38 dBFS` & Quy Chuẩn Phối Âm Chữa Lành

**BẮT BUỘC kiểm tra trước khi chèn bất kỳ file nhạc nền (BGM) nào** vào `project.json` hay dự án CapCut:

| Đo `non-speech RMS` trên khoảng nghỉ thoại (`>= 120 ms`) | Trạng thái | Hành động bắt buộc |
| :--- | :--- | :--- |
| **`RMS > -38.0 dBFS`** | `has_existing_bgm: true`<br>`allow_new_bgm: false` | **TUYỆT ĐỐI KHÔNG chèn chồng BGM mới** (chống đục nền & xung đột hòa âm). Giữ nguyên audio gốc; chỉ điểm nhẹ `Tactile Micro-SFX` (`30–120ms`, gain `-20 dB`) đúng mốc chuyển ý nếu thật sự cần. |
| **`RMS <= -38.0 dBFS`** *(hoặc im lặng số `null`)* | `has_existing_bgm: false`<br>`allow_new_bgm: true` | Được phép phối **01 lớp BGM chữa lành** (`03_Spa - Chữa Lành`, `04_Piano - Buồn`, `05_Acoustic` hoặc `02_Chill - Lofi` trong `TLH\Edit\01_Nhạc Nền (BGM)`), đặt `gain_db: -15` đến `-14` kèm `sidechaincompress` (`threshold=0.03:ratio=10:attack=20:release=500`) để BGM lùi sâu `-14` đến `-16 dB` dưới giọng. |

- **Chuẩn âm lượng đầu ra**: **`-14.0 LUFS`** (cho phép `-14.0` đến `-16.0 LUFS`, True Peak **`<= -1.5 dBTP`**).
- **Chống vỡ tiếng (Clipping)**: Không nhân âm lượng cứng kiểu `1.95×` làm chạm đỉnh đỏ; luôn dùng chuẩn hóa `loudnorm=I=-14:TP=-1.5:LRA=9` (hoặc `I=-16` cho bản thoại thuần trước khi mix).
- **Cấm SFX nổ rền rẻ tiền**: Không dùng `Boom / Impact` nặng trong video Đạo lý / Chữa lành; chỉ dùng âm xúc giác êm (`Soft Whoosh`, `Paper Turn`, `Gentle Chime`) dưới giọng `-14` đến `-20 dB`, không rơi lạc vào khoảng lặng.

---

## 5. Khóa Cứng 5 Vùng Đen Cấm `9:16` (`1080×1920`) Cho Phụ Đề & Chữ

Áp dụng đồng bộ 100% theo `C:\AI\full studio\edit\canvas-tools\safe_zone_9x16.py` cho mọi phụ đề, tiêu đề chương, số thứ tự và thẻ chữ trên video dọc `9:16`:

| # | Vùng Đen Cấm TikTok × Reels | Giới hạn cấm (px trên `1080×1920`) | Ngưỡng an toàn V7 (có đệm `2–4px`) | Tọa độ CapCut tương ứng |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Đỉnh màn hình** (Tab / Pin / Đồng hồ) | `Y = 0 .. 248 px` | **`Y >= 250 px`** | `Y <= +0.740` |
| 2 | **Đáy màn hình** (Caption / Tên nhạc) | `Y = 1548 .. 1920 px` | **`Y <= 1545 px`** | `Y >= -0.609` |
| 3 | **Lề trái** | `X = 0 .. 52 px` | **`X >= 54 px`** | `X >= -0.900` |
| 4 | **Lề phải nửa trên** (`Y < 860 px`) | `X = 1026 .. 1080 px` | **`X <= 1024 px`** | `X <= +0.896` |
| 5 | **Cột nút tương tác Phải–Dưới** (`Y = 860 .. 1548 px`) | `X = 886 .. 1080 px` | **`X <= 884 px`** | `X <= +0.637` |

> **Cảnh báo nâng cấp bắt buộc từ bản Đạo lý cũ lên V7**: Draft Đạo lý cũ đặt phụ đề ở `y = -0.86` (`Y ≈ 1785 px`) nằm sâu trong **Vùng Đen Đáy (`> 1548 px`)** nên bị giao diện TikTok/Reels che mất chữ! Từ chuẩn V7 trở đi:
> - **Dải phụ đề Storytelling `9:16` bắt buộc**: đặt gọn trong vùng **`Y = 1360 .. 1525 px`** (CapCut **`Y = -0.45` đến `-0.58`**).
> - **Căn ngang tránh cột nút Phải–Dưới**:
>   - Nếu căn giữa khung `X = 540 px` (CapCut `X = 0.0`): giới hạn bề rộng hộp phụ đề **`<= 680 px`** (`X = 200 .. 880 px`).
>   - Nếu cần bề rộng tối đa **`830 px`** (`X = 54 .. 884 px`): dịch tâm về **`X = 469 px`** (CapCut **`X = -0.1315`**).
> - **Thông số ASS an toàn khi đốt sub bằng `vf`**: `PlayResX: 1080`, `PlayResY: 1920`, `Alignment: 2`, **`MarginL: 56`**, **`MarginR: 198`**, **`MarginV: 395`** (đáy chữ dừng ở `Y = 1525 px <= 1545 px`, mép phải dừng ở `X = 882 px <= 884 px`).
> - **Ngắt dòng sạch**: tối đa `30–36 ký tự/dòng` (tối đa 2 dòng), không ngắt giữa con số (`60 %`), không dòng cụt 1 chữ, gộp câu ngắn `< 0.40s` vào dòng liền kề để không nhấp nháy.

---

## 6. Tăng Tốc Mã Hóa GPU NVIDIA `h264_nvenc` & Bộ Lệnh `vf` Chuẩn

Mọi bước tách clip tạm, đốt phụ đề và xuất video cuối **bắt buộc thực hiện trên ổ cứng cục bộ tốc độ cao** (`C:\AI\full studio` hoặc `D:\AI\full studio`, tuyệt đối không ghi file trung gian qua ổ mạng `Z:\`), và ưu tiên bộ mã hóa phần cứng GPU NVIDIA `h264_nvenc`:

```powershell
# Thông số mã hóa GPU chuẩn (đã tích hợp tự động trong edit/vf/render.py):
# -c:v h264_nvenc -preset p5 -rc vbr -cq 18 -b:v 0 -pix_fmt yuv420p -r 30 -movflags +faststart
```

### Quy trình lệnh `vf` vận hành 1 tập chuẩn V7
Chạy từ thư mục `C:\AI\full studio\edit` với Python 3.11 UTF-8:

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'

# 1. Xem ảnh kiểm tra clip trước khi gán cỡ cảnh T / Tr / C (chép %TEMP%\vf_look.jpg ngay)
& $py -X utf8 -m vf look projects\dao-ly-tapN\media\c01.mp4 0.5 5.5

# 2. Lập kế hoạch nhịp cỡ cảnh T/Tr/C, kiểm non-speech RMS & xuất EDL + project.json
& $py -X utf8 'C:\AI\full studio\.agents\skills\dao-ly-storytelling-vf\scripts\dao_ly_shot_cadence_planner.py' `
    --transcript-json projects\dao-ly-tapN\transcript.json `
    --audio-probe projects\dao-ly-tapN\voice\voice_all.wav `
    --out-edl projects\dao-ly-tapN\edl_v7.json `
    --vf-project-out projects\dao-ly-tapN\project.json

# 3. Kiểm luật bắt buộc sau MỌI lần sửa (0 lỗi rung > 0.5, 0 lỗi lặp cỡ cảnh liền kề)
& $py -X utf8 -m vf check projects\dao-ly-tapN\project.json

# 4. Render GPU h264_nvenc (KHÔNG dùng --vertical nếu nguồn & canvas đã là 9:16 1080x1920!)
& $py -X utf8 -m vf render projects\dao-ly-tapN\project.json 'D:\XUẤT CAPCUT\261128 DaoLy TapN final.mp4'

# 5. (Tùy chọn) Xuất nháp CapCut (không ghi đè draft có sẵn / đang mở .locked)
& $py -X utf8 -m vf capcut projects\dao-ly-tapN\project.json dao-ly-tapN-v7 --audio one
```

- **Bẫy `--vertical`**: Cờ `--vertical` chỉ dùng khi cắt nguồn **ngang `16:9`** sang dọc `9:16`. Nếu nguồn đã dọc `9:16` và `canvas` là `1080×1920`, **KHÔNG truyền `--vertical`**.
- **Nghiệm thu QC trước khi bàn giao**: Sau khi xuất MP4 Final, bắt buộc chạy cổng kiểm định độc lập `video-qc-auditor` (`video_qc_gate.py`) tạo tệp chứng nhận `.qc_pass.json`, đặt tên chuẩn `<YYMMDD> <Thương hiệu/Series> <tên tiếng Việt có dấu> final.mp4` rồi mới chép sang kho Google Drive đích.

---

## 7. Công Cụ Tự Động V7: `dao_ly_shot_cadence_planner.py`

Công cụ [scripts/dao_ly_shot_cadence_planner.py](./scripts/dao_ly_shot_cadence_planner.py) (thuần Python 3.11 UTF-8) tự động hóa toàn bộ phần đạo diễn nhịp cảnh, kiểm lỗi và xuất EDL JSON sẵn sàng render:

- **Tự phân tích cảm xúc từng câu thoại tiếng Việt** (`hook_open`, `enumeration_anchor`, `emotion_peak`, `context_bridge`, `breath_wide`) và gom/tách thời lượng cảnh hợp lý (`2.4s – 6.5s`).
- **Bộ tối ưu quy hoạch động cỡ cảnh `T → Tr → C → Tr → T`**: đảm bảo **0% jump-cut cùng cỡ cảnh liền kề**, giữ tỷ lệ cảnh Toàn `T` trong đúng dải **`25% – 35%`**, mở `T` – khép `T`, ưu tiên `C` đúng cao trào cảm xúc.
- **Bộ kiểm định 5 Vùng Đen Cấm `9:16`**: tính tọa độ hộp phụ đề (`bbox_px`, `capcut_norm`, `ass_margins`), tự động định dạng số/dấu gạch ngang mục Đạo lý và xác nhận `0` pixel tràn vùng đen.
- **Đo `non-speech RMS (dBFS)`** (khi truyền `--audio-probe`): tự ra quyết định `allow_new_bgm` theo đúng ngưỡng `-38.0 dBFS`.
- **Xuất sẵn EDL JSON + cấu hình GPU `h264_nvenc` + mẫu `vf` `project.json`**.

### Các lệnh kiểm thử & vận hành nhanh
```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$planner = 'C:\AI\full studio\.agents\skills\dao-ly-storytelling-vf\scripts\dao_ly_shot_cadence_planner.py'

# Chạy bộ tự kiểm định toàn diện (bắt buộc in SELF_TEST_OK)
& $py -X utf8 $planner --self-test

# Sinh EDL JSON từ transcript Whisper / VoiceStudio
& $py -X utf8 $planner --transcript-json transcript.json --out-edl edl_v7.json
```
