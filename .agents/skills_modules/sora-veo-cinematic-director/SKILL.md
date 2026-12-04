---
name: sora-veo-cinematic-director
description: >-
  Đạo diễn cảnh quay điện ảnh và biên dịch kịch bản thành prompt Việt–Anh cho OpenAI Sora Plus (sora-driver.js), Google Veo trên Flow và Gemini Web Pro. Dùng khi cần chọn cỡ cảnh và tiêu cự anamorphic, thiết kế ánh sáng vật lý, giữ trục 180°, khóa ảnh SKU thật hoặc dàn khung riêng cho 9:16 và 16:9.
---

# Siêu Kỹ Năng #55 · Sora × Veo Cinematic Director · V10

## Lập shot list

1. Chốt hành động, điểm nhìn và vị trí tương đối của nhân vật với các mốc cố định. Mỗi cú có một hành động chính quan sát được. Ghi trạng thái đầu và cuối bằng tư thế, hướng nhìn, vị trí đạo cụ và điểm tiếp xúc đủ cụ thể để nối cảnh.
2. Xen cảnh Toàn `WS` và Trung toàn `MLS` vào các cú trung và cận. Dùng chúng để mở địa lý, theo hành động toàn thân hoặc tái lập không gian sau khi đổi vị trí. Giữ tổng số `WS` và `MLS` ở mức **25–35% số cú của chuỗi**, tính theo số cú. Một chuỗi 3 cú có 1 cú Toàn, chuỗi 7 cú có 2. Rà từng cặp Toàn liền nhau trong cùng cảnh và giữ cặp đó khi mỗi cú cung cấp thông tin bố cục khác nhau.
3. Ghi hai ngôn ngữ trong từng trường mô tả. Dùng cùng nhân vật, hành động, thứ tự và mốc vật lý trong bản Việt và bản Anh. Tách bố cục bằng `framing` khi cách đặt chủ thể hoặc hướng nhìn cần thay đổi giữa hai tỷ lệ.

## Ống kính, ánh sáng và động tác máy

| Ống kính anamorphic | Quyết định dàn cảnh |
| --- | --- |
| **24 mm** | Dùng cho WS mở không gian, tiền cảnh và hậu cảnh có chiều sâu rõ. Giữ gương mặt chính cách xa mép khung khi máy đến gần. |
| **35 mm** | Dùng cho MLS hoặc MS cần đọc cả cử chỉ và bối cảnh, nhất là cú bám nhân vật di chuyển. |
| **50 mm** | Dùng cho MS hoặc MCU cần đọc nét mặt và giữ bối cảnh vừa đủ để nối hướng nhìn. |
| **85 mm** | Dùng cho CU hoặc ECU của biểu cảm, bàn tay hoặc thao tác. Chốt mặt phẳng nét và giữ đủ khoảng nét cho chuyển động. |

Chọn vị trí máy theo phối cảnh và trục hành động trước khi chọn tiêu cự. Giữ đặc tính anamorphic trong cả bản dọc lẫn bản ngang. Dùng flare khi có nguồn sáng thực đi vào góc ống kính.

- **Ánh sáng có nguồn.** Nêu nguồn chính nhìn thấy hoặc hợp lý trong bối cảnh, hướng trên sơ đồ trường quay và độ cứng bóng. Ví dụ, cửa sổ lớn bên trái tạo bóng mềm, tường đối diện hắt sáng nhẹ vào má phía tối. Giữ hướng bóng, phản xạ và độ suy giảm sáng theo vị trí nguồn, khoảng cách và vật liệu. Dùng `kelvin` khi màu của nguồn chính là một mốc nối cảnh. Chỉ đổi ánh sáng giữa hai cú liền nhau khi kịch bản có nguyên nhân quan sát được.
- **Chuyển động có động lực.** Ghi điều gì kích hoạt máy và máy dừng ở đâu. Dolly tiến khi biểu cảm đổi, truck để lộ lối đi, track theo bước chân, arc để lộ tương quan hai người. Nếu hành động đã đủ dẫn mắt, giữ máy cố định. Khớp gia tốc, quán tính, parallax, điểm tì và trọng tâm của người hoặc vật đang chuyển động.

## Trục 180° và continuity

- Lập một đường hành động cho mỗi cặp nhân vật hoặc hướng di chuyển. Trong cùng `scene`, giữ `axis.id` và quy ước A/B theo sơ đồ cố định. Ghi mốc vật lý để mô tả được phía đặt máy. `screen_direction` là hướng chuyển động hoặc hướng nhìn **trên màn hình lúc vào cú**, `ltr` cho trái → phải và `rtl` cho phải → trái.
- Đổi phía bằng một cú trung tính `side: "on-axis"` ngay trước cú sang phía mới, hoặc một cú máy di chuyển liên tục có `cross_to` và cho thấy điểm vượt trục. Với cùng một hướng vật lý, hình chiếu trên màn hình đảo chiều sau khi máy sang phía kia. Dùng `axis: null` cho cú thật sự không cần trục. Trạng thái của trục đã có hiệu lực vẫn được giữ qua cú này.
- Với K4 *Chuyện Trong Nhà*, dùng `profile: "k4"` để cả hai bản prompt giữ ba mục `IMAGE XUẤT HIỆN`, `CHỐT KHÔNG GIAN & VỊ TRÍ`, `BẮT ĐẦU PROMPT`. Sao chép `continuity.end` của cú trước vào `continuity.start` của cú sau ở cả hai ngôn ngữ. `duration_seconds` là thời lượng dựng từ 1 đến 15 giây. Chọn thời lượng tạo khả dụng trên công cụ và cắt về thời lượng dựng.

## Khóa SKU thật cho từng cú

- Mọi cú có bao bì, hộp, chai, gói, vỉ hoặc nhãn sản phẩm đều phải khai báo `product` và `refs.SKU_REF`. Chọn ảnh thật đúng SKU, quy cách và phiên bản nhãn. Mô tả vai trò của sản phẩm trong hành động ở `product`, rồi lấy hình dáng, màu và chữ nhãn từ ảnh. Với ảnh tham chiếu nhân vật hoặc bối cảnh, kiểm tra cả phần rìa ảnh để tránh đưa nhầm SKU khác vào.
- Khi thiếu ảnh thật, dàn lại cú với người, không gian và đạo cụ phi thương mại. Bỏ mọi mô tả sản phẩm, kể cả hộp trắng, bao bì ẩn danh hoặc hình khối đóng vai bao bì. Rà mô tả ở cả hai ngôn ngữ. Bộ biên dịch chặn trường `product` thiếu ảnh cục bộ và quét từ vựng bao bì phổ biến trong các trường mô tả tự do.
- Khi `requires_sku_attachment` là `true`, đính kèm tệp tại `refs.SKU_REF` vào **chính lượt tạo của mỗi cú và mỗi tỷ lệ**. Dừng lượt tạo nếu adapter hoặc giao diện chưa xác nhận ảnh đã gắn. Trước khi duyệt clip, đối chiếu bao bì, nhãn và số lượng sản phẩm với ảnh thật. Loại clip có bao bì tự sinh hoặc sai SKU. Bộ biên dịch kiểm tra tệp và chữ ký định dạng, còn việc xác nhận ảnh đúng SKU và duyệt hình ảnh nằm ở khâu đạo diễn.

## Biên dịch và giao prompt

Chạy bộ biên dịch ở `.agents/skills/sora-veo-cinematic-director/scripts/sora_veo_shot_compiler.py` từ thư mục gốc Full Studio. Đối số `--engine` chọn cách viết prompt. Chọn theo công cụ mà dự án yêu cầu hoặc theo thứ tự tạo video mặc định của Full Studio khi dự án chưa chỉ định.

| Engine | Cách giao prompt |
| --- | --- |
| `sora` | Dùng với OpenAI Sora Plus qua `sora-driver.js` khi adapter cung cấp chế độ phù hợp. Giao một cú liền, với hành động chia thành nhịp thấy được. |
| `veo-flow` | Dùng với Google Veo trên Flow. Gắn ảnh tham chiếu ở chế độ hỗ trợ ảnh và giữ mốc trong khung đầu/cuối. |
| `gemini-pro` | Dùng với Gemini Web Pro. Giữ một hành động quan sát được và một đường máy rõ ràng. |

```powershell
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/sora_veo_shot_compiler.py' --shots-json 'shots.json' --engine veo-flow --out-json 'shot-prompts.json'
```

Manifest chứa hai danh sách cùng thứ tự cú máy. Chọn `prompts.vi` hoặc `prompts.en` cho từng lượt tạo và chuyển ảnh từ `refs` sang đầu vào đính kèm của công cụ. Công cụ biên dịch làm việc với JSON và ảnh cục bộ.

| Khóa trong manifest | Bố cục và nơi xuất clip |
| --- | --- |
| `9:16` | 1080×1920, xuất tại thư mục bàn giao. Dàn chiều sâu theo trục dọc, giữ nét mặt và thao tác chính trong khung. Với chữ, phụ đề và thẻ UI, dùng `54 ≤ X ≤ 1024`, `248 ≤ Y ≤ 1548`; riêng `860 ≤ Y ≤ 1548` giữ `X ≤ 884`. Manifest ghi các giới hạn trong `overlay_safe_zone`. |
| `Ngang\16:9` | 1920×1080, xuất vào thư mục con `Ngang\`. Chừa khoảng đón hướng nhìn, ưu tiên giữ mốc địa hình ở hai bên khung. |

Hai bản dùng cùng hành động, mốc nối cảnh và trục. Dàn lại vị trí và khoảng trống trong mỗi tỷ lệ trước khi chuyển prompt. Kiểm tra danh sách `cadence.adjacent_wides_in_scene`, rồi duyệt khung đầu/cuối và tỷ lệ khung thực của clip đã tạo.

### Hợp đồng JSON

Tệp UTF-8 chứa `shots` theo thứ tự dựng và `profile` tùy chọn (`standard` mặc định, hoặc `k4`). Mỗi trường mô tả có dạng `{"vi":"…","en":"…"}`. `id`, `scene` và ID trục dùng chữ ASCII, số, gạch dưới hoặc gạch ngang, bắt đầu bằng chữ hoặc số. `id` của cú máy là duy nhất. Thư mục cha của `--out-json` phải có sẵn.

| Trường | Giá trị và điều kiện |
| --- | --- |
| `size`, `lens_mm`, `duration_seconds` | `EWS`, `WS`, `MLS`, `MS`, `MCU`, `CU`, `ECU`. Tiêu cự là số nguyên 24, 35, 50 hoặc 85. Thời lượng là số trong khoảng 1–15. |
| `setting`, `action`, `motion` | Hai trường mô tả song ngữ và đối tượng `motion` có `type` là `locked`, `pan`, `tilt`, `dolly-in`, `dolly-out`, `truck`, `track`, `arc`, `crane` hoặc `handheld`. `reason` song ngữ bắt buộc khi máy chuyển động. |
| `lighting` | `source` song ngữ, `direction` là `set-left`, `set-right`, `set-front`, `set-back` hoặc `overhead`, `quality` là `soft` hoặc `hard`. Tùy chọn `fill` song ngữ và `kelvin` là số nguyên dương. |
| `axis` | `null` hoặc đối tượng có `id` và `side` là `A`, `B` hoặc `on-axis`. Tùy chọn `screen_direction` ở phía A/B và `cross_to` cho cú di chuyển vị trí máy qua trục. |
| `framing`, `continuity` | Tùy chọn cặp mô tả song ngữ cho từng khóa `framing["9:16"]`, `framing["16:9"]`. `continuity` chứa `start` và `end` song ngữ, bắt buộc với K4. |
| `refs`, `product` | `refs` ánh xạ khóa tham chiếu tới ảnh PNG, JPEG hoặc WebP cục bộ. Đường dẫn tương đối tính từ thư mục của `--shots-json`. `product` song ngữ phải đi cùng khóa chính xác `SKU_REF` trong `refs`. |

Ví dụ tối thiểu gồm một cú Toàn mở không gian, một cú Trung bám hành động và một cú Cận cho điểm nhìn.

```json
{
  "shots": [
    {
      "id": "S01",
      "scene": "studio",
      "size": "WS",
      "lens_mm": 24,
      "duration_seconds": 3,
      "setting": {"vi": "An đứng giữa bàn và cửa sổ. Máy ở phía lối vào.", "en": "An stands between the table and the window. Camera is on the entrance side."},
      "action": {"vi": "An nhìn về cửa sổ rồi bước tới.", "en": "An looks toward the window, then steps toward it."},
      "motion": {"type": "locked"},
      "lighting": {
        "source": {"vi": "Cửa sổ có rèm mỏng", "en": "Window through a sheer curtain"},
        "direction": "set-left",
        "quality": "soft"
      },
      "axis": {"id": "table-window", "side": "A", "screen_direction": "ltr"},
      "framing": {
        "9:16": {"vi": "Giữ tay và cửa sổ trong cùng cột hình.", "en": "Keep the hands and window aligned vertically."},
        "16:9": {"vi": "Giữ cả bàn và cửa sổ ở hai bên khung.", "en": "Hold the table and window on opposite sides of the frame."}
      }
    },
    {
      "id": "S02",
      "scene": "studio",
      "size": "MS",
      "lens_mm": 50,
      "duration_seconds": 2.5,
      "setting": {"vi": "An đi từ bàn tới bậu cửa. Máy ở phía lối vào.", "en": "An walks from the table to the sill. Camera stays on the entrance side."},
      "action": {"vi": "An đặt bàn tay lên bậu cửa.", "en": "An sets one hand on the sill."},
      "motion": {
        "type": "track",
        "reason": {"vi": "Bám bước chân và dừng cùng bàn tay tại bậu.", "en": "Follow the steps and settle as the hand reaches the sill."}
      },
      "lighting": {
        "source": {"vi": "Cửa sổ có rèm mỏng", "en": "Window through a sheer curtain"},
        "direction": "set-left",
        "quality": "soft"
      },
      "axis": {"id": "table-window", "side": "A", "screen_direction": "ltr"}
    },
    {
      "id": "S03",
      "scene": "studio",
      "size": "CU",
      "lens_mm": 85,
      "duration_seconds": 2,
      "setting": {"vi": "An tựa tay lên bậu cửa. Máy ở phía lối vào.", "en": "An rests a hand on the sill. Camera remains on the entrance side."},
      "action": {"vi": "An nhìn ra sân và thở ra.", "en": "An looks out into the courtyard and exhales."},
      "motion": {"type": "locked"},
      "lighting": {
        "source": {"vi": "Cửa sổ có rèm mỏng", "en": "Window through a sheer curtain"},
        "direction": "set-left",
        "quality": "soft"
      },
      "axis": {"id": "table-window", "side": "A", "screen_direction": "ltr"}
    }
  ]
}
```

Kiểm thử trình biên dịch bằng Python 3.11. Thành công khi đủ 12 ca đạt, hiện `SELF_TEST_OK` và mã thoát 0.

```powershell
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/sora_veo_shot_compiler.py' --self-test
```

## Công Cụ V12 · Macro Commercial Director

Dùng `scripts/broll_product_macro_director.py` khi cần bộ B-roll chất liệu cao cấp. Bộ công cụ sinh một cú đại cảnh hoặc toàn cảnh mở không gian (`WS`, 35mm f/4), sau đó là ba cú cận hoặc đặc tả Macro (`100mm Macro f/2.8`, phóng đại gần 1:1, mặt phẳng nét mỏng vài milimét). Mỗi cú ghi tốc độ quay vật lý theo đúng hiện tượng, ví dụ 1000 fps cho giọt rơi và vương miện nước, 240–500 fps cho dầu sôi, vụn giòn hay lụa gợn, 60 fps cho khói thảo mộc và tua nhanh 0.5 fps cho sợi yến ngậm nước. Manifest cũng ghi `speed_factor` tương ứng với tốc độ phát `--fps` (24, 25 hoặc 30).

| `--product-type` | Hiện tượng chính |
| --- | --- |
| `serum-drop` | Giọt thắt cổ rồi tách khỏi đũa, vương miện nước với cột Worthington, màng serum loang tạo vân sáng khúc xạ (caustic) |
| `herbal-tea` | Cánh hoa nở trong dòng đối lưu, khói chuyển từ chảy tầng sang chảy rối, dải màu trà khuếch tán |
| `softgel-capsule` | Viên nang rơi xuống nước kéo theo vệt bọt khí, lăn chậm rồi dừng, vỏ cong hội tụ ánh sáng |
| `crispy-chicken` | Dầu 175°C chảy thành màng rồi nhỏ giọt, vỏ giòn nứt gãy, hơi nóng bốc lên từ thớ thịt |
| `birds-nest` | Sợi yến ngậm nước nở trong (tua nhanh), sợi dai kéo giãn trên thìa sứ, hơi ấm từ bát yến chưng |
| `silk-fabric` | Sóng lụa lan theo luồng khí, ánh óng dị hướng trên thớ dệt, lụa rơi chậm vì lực cản không khí |
| `powder-dissolve` | Bột phá sức căng bề mặt rồi chìm thành mây, xoáy tan, nước chuyển từ đục sang trong |

- **Luật chống hộp giả.** Công cụ chỉ thêm cú Hero `CU` 100mm có bao bì khi `--sku-ref` trỏ tới ảnh PNG, JPEG hoặc WebP thật và chữ ký tệp hợp lệ. Cú Hero có `requires_sku_attachment: true` và đường dẫn tuyệt đối trong `refs.SKU_REF`. Gắn ảnh vào chính lượt tạo của từng tỷ lệ. Khi thiếu `--sku-ref`, hoặc ảnh sai định dạng, sai chữ ký hay không tồn tại, `sku_gate.status` nhận giá trị `absent` hoặc `rejected` và manifest chỉ quay chất liệu, nguyên liệu thuần khiết. Mọi prompt chính của các cú chất liệu đều được quét từ vựng bao bì Việt–Anh. Lệnh dừng với mã 2 nếu quét thấy từ vựng bao bì.
- **Tách hai bản.** `--aspect both` (mặc định) tạo prompt riêng cho `9:16` (1080×1920, xuất tại thư mục gốc, có `overlay_safe_zone`) và `16:9` (1920×1080, `out_dir: "Ngang"`). Đặt `--aspect` là `9:16` hoặc `16:9` nếu chỉ cần một bản.
- **Nhịp và thời lượng.** Thời lượng dựng xếp theo nhịp sóng Nhanh–Nhanh–Chậm, không có quá 3 cú liền nhau cùng độ dài (`checks.wave_pacing_ok`). `generate_seconds` là số giây tạo trên công cụ, từ 3 đến 8 giây. Cắt clip về `duration_seconds` khi dựng.
- **Negative prompt.** Trường `negative` chỉ dùng cho ô negative prompt của công cụ, không ghép vào prompt chính. `--engine` có các lựa chọn `sora`, `veo-flow` (mặc định, chế độ Thành phần) và `gemini-pro`.

```powershell
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/broll_product_macro_director.py' --product-type birds-nest --sku-ref 'SP_YEN_CUTOUT.png' --aspect both --out-json 'macro-broll.json'
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/broll_product_macro_director.py' --self-test
```

Lệnh `--self-test` chạy 10 ca kiểm thử. Kết quả đạt khi in `SELF_TEST_OK` và thoát với mã 0.

## Công Cụ V18 — Bộ Dịch Vật Lý Ống Kính & Chuyển Động Máy

Dùng `scripts/camera_lens_movement_physics_translator.py` để dịch trực tiếp ghi chú đạo diễn tiếng Việt (`--director-notes-json`) sang thông số ống kính, độ sâu trường ảnh, cơ học chuyển động máy và prompt song ngữ Việt–Anh tối ưu riêng cho `--engine {gemini-pro,flow,sora}`.

| Hồ sơ ống kính vật lý | Cỡ cảnh / Thông số | Khi nào kích hoạt từ ghi chú đạo diễn |
| --- | --- | --- |
| **`24mm Wide Steadicam`** | `WS`, `f/2.8`, góc nhìn `84°` | Toàn cảnh, đại cảnh, góc rộng, đi steadicam theo nhân vật mở không gian, hành lang, phòng khám (`steadicam-glide`, parallax mạnh, giữ mặt cách mép khung ≥18%). |
| **`35mm Environmental Prime`** | `MLS`, `f/2.0`, góc nhìn `63°` | Trung toàn đời thường, phóng sự, cầm tay vai máy `~6kg` (`controlled-handheld`) giữ trọn cử chỉ và bối cảnh phòng. |
| **`40mm Anamorphic T2.0`** | `MS`, `T2.0`, góc nhìn `57°` | TVC điện ảnh, hậu cảnh bầu dục tinh tế, chạy cung `parallax-orbit-arc` hoặc đẩy dolly chậm. |
| **`50mm Natural Cinema Prime`** | `MS`/`MCU`, `f/2.0`, góc nhìn `47°` | Trung cảnh ngồi bàn tư vấn, đối thoại ngang tầm mắt 0% méo hình, khóa chân dầu `tripod-locked` hoặc `lateral-truck-slider`. |
| **`85mm f/1.8 Creamy Portrait`** | `CU`, `f/1.8`, góc nhìn `28.5°` | Chân dung cận mặt, biểu cảm, ánh mắt, xóa phông mịn kem khóa nét con ngươi mắt gần máy (`slow-dolly-in`, `rack-focus-pull`). |
| **`100mm Macro Probe`** | `ECU`, `f/2.8`, phóng đại `1:1` | Siêu cận đặc tả giọt serum, sợi yến, viên nang, bột tan, bề mặt chất liệu với ray cơ giới siêu êm `macro-probe-push` (mặt phẳng nét 2–6 mm). |

- **Tự khóa `"mặt bàn trống gọn gàng"` khi không có `SKU_REF`.** Mọi cú không truyền `SKU_REF` hoặc truyền tệp không đạt chuẩn tách nền **`SP_*_CUTOUT.png`** (sai tên, thiếu tệp, hỏng chữ ký PNG hoặc ảnh RGB thiếu kênh Alpha) đều tự động hạ về chế độ khóa bề mặt sạch (`sku_gate.clean_table_locked: true`), chèn chuẩn `"mặt bàn trống gọn gàng"` vào prompt và lọc sạch từ vựng bao bì rò rỉ khỏi prompt dương tính (bật `--strict-sku` để dừng ngay với mã 2 nếu phát hiện bao bì không gắn `SP_*_CUTOUT.png`).
- **Cưỡng chế `0% Bling` cho `AVPM` (An Vượng Pharma).** Khi thương hiệu là `AVPM` / `An Vượng Pharma`, bộ dịch tự động loại bỏ mọi từ khóa lấp lánh, kim tuyến, bụi vàng, ngôi sao, `lens flare` khỏi prompt dương tính, đưa ánh sáng về chất mềm trung thực tự nhiên và khóa `0% Bling` trong `negative_prompt`.
- **Chuẩn 5 Vùng Đen Cấm `9:16` & Tên bàn giao `YYMMDD` tách `Ngang\`.** Mỗi lượt dịch xuất riêng `9:16` (`1080×1920`, vùng an toàn tuyệt đối `X=54..884, Y=250..1545`, tên `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`) và `Ngang\16:9` (`1920×1080`, `folder: "Ngang"`). Hỗ trợ kiểm tra vùng `overlay_regions_9x16` (thêm `--strict-safe-zone` để chặn chạm Vùng Đen Cấm), kiểm tra trục 180° và giới hạn tối đa 3 ảnh Ingredients trên `flow` (`videoMode: "reference"`).

```powershell
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/camera_lens_movement_physics_translator.py' --director-notes-json 'director-notes.json' --engine flow --out-prompts-json 'v18-prompts.json'
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/camera_lens_movement_physics_translator.py' --self-test
```

Lệnh `--self-test` chạy 18 ca kiểm thử V18. Kết quả đạt khi in `SELF_TEST_OK` và thoát với mã 0.

## Công Cụ V21 — Thư Viện 18 Sơ Đồ Ánh Sáng Vật Lý Điện Ảnh 3 Điểm & Giờ Vàng

Dùng `scripts/golden_hour_and_studio_lighting_setup_library.py` để chọn và biên dịch 18 sơ đồ ánh sáng vật lý 3 điểm (Key / Fill / Rim / Practicals + độ suy giảm sáng nghịch đảo bình phương & nhiệt độ màu Kelvin) thành khối khóa ánh sáng song ngữ Việt–Anh tối ưu riêng cho **Gemini Web Pro**, **Google Flow** (`videoMode: "reference"`) và **OpenAI Sora Plus** (`sora-driver.js`).

| Nhóm & Khóa sơ đồ (`--lighting-key`) | Tỷ lệ tương phản & Kelvin (`Key / Fill / Rim`) | Chủ thể ưu tiên (`--subject-type`) |
| --- | --- | --- |
| `rembrandt` | `4:1` · `4600K / 4800K / 3400K` | `family_drama`, `pharmacist` |
| `butterfly-high-key` | `1.5:1` · `5400K / 5400K / 5600K` | `pharmacist`, `clinic_interior` |
| `warm-window-practicals` | `3:1` · `4500K / 4200K / 2700K` | `family_drama`, `pharmacist` |
| `golden-hour-backlight-haze` | `3.5:1` · `5600K / 5800K / 3200K` | `family_drama`, `product_macro`, `pharmacist` |
| `golden-hour-side-window` | `4:1` · `3400K / 5600K / 3200K` | `family_drama`, `product_macro`, `pharmacist` |
| `loop-soft-pharmacist` | `2.2:1` · `5200K / 5200K / 5400K` | `pharmacist`, `clinic_interior` |
| `book-light-clamshell` | `1.6:1` · `5200K / 5200K / 5500K` | `pharmacist`, `product_macro` |
| `split-chiaroscuro-tension` | `8:1` · `4400K / 5800K / 6000K` | `family_drama` |
| `broad-editorial-clinic` | `2:1` · `5400K / 5400K / 4000K` | `clinic_interior`, `pharmacist` |
| `motivated-cool-night-interior` | `5:1` · `6200K / 6000K / 2800K` | `family_drama` |
| `overhead-surgical-clean` | `1.8:1` · `5600K / 5600K / 5800K` | `clinic_interior`, `pharmacist` |
| `cross-key-dialogue-two-shot` | `2.8:1` · `4800K / 4800K / 3600K` | `family_drama`, `pharmacist` |
| `macro-specular-strip-diffusion` | `2.5:1` · `5500K / 5500K / 5600K` | `product_macro` |
| `macro-backlight-caustic-translucency` | `3:1` · `4600K / 5200K / 4800K` | `product_macro` |
| `macro-raking-texture-side` | `4.5:1` · `4800K / 5200K / 5000K` | `product_macro` |
| `golden-hour-clinic-morning` | `2.4:1` · `4600K / 5400K / 4300K` | `clinic_interior`, `pharmacist`, `family_drama` |
| `soft-cloudy-daylight-natural` | `1.7:1` · `5800K / 5600K / 5600K` | `pharmacist`, `family_drama`, `clinic_interior` |
| `tungsten-dining-hearth-3200k` | `3.2:1` · `3200K / 3000K / 5200K` | `family_drama`, `product_macro` |

- **Ngữ cảnh chủ thể (`--subject-type`) & `auto`.** Hỗ trợ 4 chế độ `pharmacist`, `family_drama`, `product_macro`, `clinic_interior`. Nếu đặt `--lighting-key auto`, thư viện tự chọn sơ đồ mặc định phù hợp nhất cho từng chủ thể (`loop-soft-pharmacist`, `warm-window-practicals`, `macro-specular-strip-diffusion`, `broad-editorial-clinic`).
- **Cưỡng chế `0% Bling` cho `AVPM` (`--brand AVPM` / `An Vượng Pharma`).** Tự động loại bỏ mọi từ khóa lấp lánh, kim tuyến, bụi vàng, ngôi sao, `lens flare` khỏi cả khối khóa Việt–Anh, thay bằng chất sáng tản lì tự nhiên (`avpm_matte_override`) và khóa `0% Bling` trong `negative_lighting_lock`.
- **Khóa SKU `SP_*_CUTOUT.png` & Bàn trống sạch.** Khi có `--sku-ref` hợp lệ (đúng tên `SP_*_CUTOUT.png`, chữ ký PNG và có kênh Alpha), ánh sáng phản xạ được neo vào tệp sản phẩm thật; khi thiếu hoặc không đạt chuẩn, tự động khóa `"mặt bàn trống gọn gàng"` và quét sạch từ vựng bao bì (`--strict-sku` dừng mã 2).
- **Chuẩn 5 Vùng Đen Cấm `9:16` & Tên bàn giao `YYMMDD` tách `Ngang\`.** Tách riêng `9:16` (`1080×1920`, vùng an toàn tuyệt đối `X=54..884, Y=250..1545`) và `Ngang\16:9` (`1920×1080`, `folder: "Ngang"`) kèm tên chuẩn `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` và tùy chọn `--overlay-rect X,Y,W,H --strict-safe-zone`.

```powershell
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/golden_hour_and_studio_lighting_setup_library.py' --lighting-key rembrandt --subject-type family_drama --brand 'HTPM' --out-lighting-json 'lighting-lock.json'
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/golden_hour_and_studio_lighting_setup_library.py' --self-test
```

Lệnh `--self-test` chạy 18 ca kiểm thử V21. Kết quả đạt khi in `SELF_TEST_OK` và thoát với mã 0.

## Công Cụ V25 — Biên Dịch Vật Lý Pha Chế Bột Mịn, Nước Ấm Xoáy & Giọt Tinh Chất

Dùng `scripts/product_pour_splash_powder_physics_prompter.py` để biên dịch mô phỏng vật lý hạt bột mịn, dòng nước ấm xoáy và giọt tinh chất song ngữ Việt–Anh cho **chuỗi 4 bước pha chế chuẩn** (`powder_4step` hoặc `elixir_serum_4step`) hay từng bước riêng lẻ trên **Google Flow** (`videoMode: "reference"`), **Gemini Web Pro** và **OpenAI Sora Plus** (`sora-driver.js`).

| `--step-type` | Cỡ cảnh & Ống kính | FPS quay / Nhịp dựng | Hiện tượng vật lý & Điểm nối Continuity |
| --- | --- | --- | --- |
| `tear_stick` | `CU` · `85mm f/2.0` | `120 fps` · `2.0s` | Lực kéo cắt tách mượt đường khía xé 15° không nhăn thân nhãn; 2–3 hạt bột mịn lơ lửng tĩnh điện 3–6mm rồi rơi xuống (khi thiếu `SKU_REF` hạ về đong muỗng sứ trên bàn trống sạch). |
| `pour_powder` | `ECU` · `100mm Macro f/2.8` | `240 fps` · `1.5s` | Góc nghiêng 48° giải phóng dòng bột mịn 50–120 µm rơi theo trọng lực 9.81 m/s²; bụi rìa tách lớp khí động học, phá sức căng bề mặt kéo bọt khí thành mây đối lưu Rayleigh–Taylor. |
| `pour_warm_water` | `CU` · `100mm Macro f/2.8` | `120 fps` · `2.5s` | Dòng nước ấm 35–85°C rót lệch tâm 30° dọc thành ly thủy tinh: chảy tầng thuôn gọn (`A·v = const`), gợn Plateau–Rayleigh, xoáy tiếp tuyến nâng mây bột kèm hơi ấm chảy tầng và khúc xạ `IOR 1.333`. |
| `stir_dissolve` | `CU` · `100mm Macro f/2.8` | `60 fps` · `3.5s` | Đũa khuấy thủy tinh quay ~1.5 vòng/giây tạo phễu xoáy Rankine lõm 6–10mm; dải bột kéo xoắn ốc hòa tan dần chuyển từ đục mây sang dung dịch đồng nhất trong mịn. |
| `serum_drop` | `ECU` · `100mm Macro f/2.8` | `1000 fps` · `1.5s` | Giọt tinh chất độ nhớt cao thắt cổ filament và tách gọn khỏi đầu nhỏ giọt thủy tinh, dao động về hình cầu rồi tạo micro-crown, cột Worthington, 1–2 giọt vệ tinh và gợn caustic đồng tâm. |

- **Chuỗi 4 bước pha chế (`--chain-4step` hoặc bỏ trống `--step-type`).** Mặc định biên dịch trọn chuỗi `tear_stick → pour_powder → pour_warm_water → stir_dissolve` (hoặc `elixir_serum_4step` kèm `serum_drop`) theo đúng nhịp sóng `2.0s – 1.5s – 2.5s – 3.5s` (`wave_pacing_ok: true`) và khóa cầu nối `CONTINUITY BRIDGE` giữa bước trước và bước sau.
- **Khóa cứng `SKU_REF` thật (`SP_*_CUTOUT.png`) & Chống hộp giả.** Kiểm định tên `SP_*_CUTOUT.png`, chữ ký PNG và kênh Alpha trong suốt trước khi mở khóa `requires_sku_attachment: true` và `refs.SKU_REF`. Nếu thiếu hoặc sai chuẩn, công cụ tự động khóa `"mặt bàn trống gọn gàng"` và quét sạch 100% từ vựng bao bì khỏi cả prompt Việt–Anh (bật `--strict-sku` để dừng ngay với mã lỗi 2).
- **Cưỡng chế `0% Bling` cho `AVPM` (`--brand AVPM` / `An Vượng Pharma`).** Loại bỏ mọi từ khóa lấp lánh, kim tuyến, bụi vàng, ngôi sao, `lens flare` khỏi mô tả chất liệu và prompt dương tính; giữ chất sáng tản lì tự nhiên và khóa `0% Bling` trong `negative_prompt`.
- **Chuẩn 5 Vùng Đen Cấm `9:16` & Tên bàn giao `YYMMDD` tách `Ngang\`.** Tách riêng `9:16` (`1080×1920`, vùng an toàn tuyệt đối `X=54..884, Y=250..1545`) và `Ngang\16:9` (`1920×1080`, `folder: "Ngang"`) kèm tên chuẩn `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`, hỗ trợ `--overlay-rect X,Y,W,H --strict-safe-zone`.

```powershell
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/product_pour_splash_powder_physics_prompter.py' --step-type pour_powder --sku-ref 'SP_AVPM_DIEU_KINH_CUTOUT.png' --brand 'AVPM' --out-prompts-json 'v25-pour-prompts.json'
& 'C:/Users/001/AppData/Local/Programs/Python/Python311/python.exe' -X utf8 '.agents/skills/sora-veo-cinematic-director/scripts/product_pour_splash_powder_physics_prompter.py' --self-test
```

Lệnh `--self-test` chạy 18 ca kiểm thử V25. Kết quả đạt khi in `SELF_TEST_OK` và thoát với mã 0.
