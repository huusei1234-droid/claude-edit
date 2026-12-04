---
name: phim-ai-flow-prompt
description: "Quy chuẩn viết prompt tạo video bằng Flow cho phim ngắn, drama gia đình và cổ trang."
---

# Skill: Quy chuẩn làm phim AI bằng Flow

## Mục tiêu
Viết prompt video rõ ràng, có thể copy trực tiếp vào Flow, bám sát kịch bản, giữ continuity và điều khiển hình ảnh/hành động/diễn xuất chính xác.

## 1. Thời lượng
- Mỗi prompt là một cảnh/đoạn video độc lập.
- Thời lượng tùy nội dung từng cảnh, từ **1 đến tối đa 15 giây**.
- Tự cân đối thời lượng phù hợp với lượng hành động, thoại và nhịp cảm xúc của cảnh.
- Ghi rõ thời lượng đã chọn ngay đầu prompt, ví dụ: `Tạo video 6 giây...` chỉ khi cảnh thực sự cần 6 giây.
- Không mặc định mọi prompt đều 15 giây hoặc bất kỳ thời lượng cố định nào.
- Không kéo dài cảnh để đủ thời gian; không nhồi hành động/thoại khiến cảnh bị gấp.
- Giới hạn tối đa 15 giây mỗi cảnh để tránh mất điểm và đảm bảo chất lượng tạo video.
- **Không tự chia shot hoặc liệt kê Shot 1, Shot 2, Shot 3** trừ khi người dùng yêu cầu nhiều shot/cắt cảnh.
- Mặc định mô tả **một cảnh quay liền mạch**, camera và hành động diễn ra tự nhiên trong thời lượng yêu cầu.
- Nếu kịch bản cần nhiều góc máy/montage, chỉ chia shot khi người dùng yêu cầu.

## 2. Định dạng video & Xuất Kép Ngang + Dọc Độc Lập Trên Flow
- Photorealistic, live-action, người thật.
- Phong cách phim truyền hình/điện ảnh, diễn xuất chân thực.
- **Mặc định mỗi lần sản xuất video bắt buộc tạo riêng 2 lượt độc lập trên Google Flow**:
  1. **1 lượt Ngang `16:9` riêng biệt** (`size: "16:9"` → xuất `1920×1080` cho YouTube/Facebook) — **bắt buộc lưu tách riêng vào thư mục con `Ngang\`** bên trong thư mục hoàn thiện của kênh/nhãn hàng (`<Thư_mục_Kênh>\Ngang\`).
  2. **1 lượt Dọc `9:16` riêng biệt** (`size: "9:16"` → xuất `1080×1920` cho TikTok/Reels/Shorts) — lưu tại thư mục gốc hoàn thiện của kênh/nhãn hàng.
  *(Không crop từ 16:9 sang 9:16 hay ngược lại).*
- Không hoạt hình, CGI giả tạo, phong cách game.
- Không tự thêm phụ đề, chữ trên màn hình, logo hoặc watermark.

## 3. Image reference và asset
Dùng đúng ảnh tham chiếu và mã người dùng đã chỉ định:
- CH-1, CH-2...: nhân vật
- BO-1, BO-2...: bối cảnh
- PR-1, PR-2...: đạo cụ

Bắt buộc:
- Giữ nguyên 100% khuôn mặt, tóc, vóc dáng, đặc điểm cơ thể và trang phục theo image reference.
- Không redesign, không đổi quần áo, không tự thêm nhân vật.
- Không thêm đạo cụ hoặc chi tiết bối cảnh không có trong reference/kịch bản.
- Trong prompt, gọi nhân vật bằng mã image/CH, không tự mô tả ngoại hình làm sai reference.

Mỗi prompt có mục `IMAGE XUẤT HIỆN`, chỉ liệt kê ảnh thực sự xuất hiện. Không liệt kê asset không dùng.

## 4. Camera và ngôn ngữ hình ảnh
- Cận cảnh là chủ đạo: close-up/extreme close-up; medium shot chỉ khi cần thấy hành động; wide shot chỉ để xác lập không gian hoặc cho thấy hành động tổng thể.
- Khi phù hợp, ưu tiên khoảng 70–80% hình ảnh là cận cảnh/đặc tả.
- Tập trung vào mắt, biểu cảm, môi khi thoại, bàn tay, phản ứng và chi tiết hành động.
- Ưu tiên camera cố định hoặc chuyển động nhẹ có lý do.
- Tránh zoom liên tục, rung máy vô cớ, lia máy quá nhiều, toàn cảnh kéo dài.
- Mặc định không chia nhiều shot; mô tả một khung/cảnh liền mạch với chuyển động camera tinh tế.

## 5. Chốt không gian và continuity
Với cảnh có nhiều nhân vật hoặc hành động phức tạp, thêm mục `CHỐT KHÔNG GIAN`:
- Xác định trái/phải, trước/sau, vị trí đứng/ngồi, hướng nhìn, đồ vật đang ở đâu.
- Giữ trục không gian và vị trí nhân vật.
- Không tự đảo trái/phải, đổi trục, đổi bối cảnh, đổi tư thế hoặc làm đạo cụ biến mất.
- Mọi thay đổi vị trí phải có hành động chuyển tiếp rõ ràng.

## 6. Hành động rõ ràng, dứt khoát
Không để nhân vật đi lại, xoay vòng hoặc diễn hành động vô nghĩa.
Mô tả hành động theo trình tự:
1. Vị trí ban đầu.
2. Hướng nhìn.
3. Hành động bắt đầu.
4. Các bước thực hiện.
5. Phản ứng của nhân vật khác.
6. Trạng thái kết thúc.

Đối với cảnh vật, đẩy, kéo, tát, nắm, đánh hoặc hành động thể chất, mô tả động tác cụ thể và dễ hiểu. Tránh mô tả chung chung.

## 7. Thoại, voice-over và suy nghĩ nội tâm

### Thoại trực tiếp
Ghi rõ nhân vật nào nói, nói với ai, nhìn hướng nào, giọng điệu/cảm xúc và lời thoại nguyên văn.
- Nhân vật nói thành tiếng.
- Lip-sync tiếng Việt chính xác.
- Không chuyển thoại sang nhân vật khác.
- Không tự sửa, bỏ hoặc thêm lời thoại khi chưa được yêu cầu.

### Suy nghĩ nội tâm
Ghi rõ: `SUY NGHĨ TRONG ĐẦU — KHÔNG PHẢI LỜI NÓI`.
- Nhân vật không nói thành tiếng.
- Miệng đóng hoặc ở trạng thái tự nhiên; không chuyển động môi, không lip-sync.
- Không có người dẫn chuyện xuất hiện.
- Thể hiện bằng ánh mắt, biểu cảm, hơi thở và hành động.

### Voice-over người dẫn
Ghi rõ là voice-over bên ngoài.
- Nhân vật không nói và không lip-sync theo lời dẫn.
- Không xuất hiện người dẫn chuyện trừ khi yêu cầu.

Không để Flow hiểu VO/nội tâm thành thoại trực tiếp.

## 8. Phản ứng cảm xúc
Cân nhắc mô tả phản ứng cụ thể:
- Sững sờ, ngạc nhiên, nhíu mày, mím môi, né ánh mắt.
- Cắn môi, cố kìm nước mắt, mắt đỏ, thở chậm.
- Tức giận, bất lực, chột dạ, tự ái, khinh thường, đau lòng.
Diễn xuất tự nhiên, không cường điệu nếu kịch bản không yêu cầu.

## 9. Thoại và thời lượng
- Không nhồi quá nhiều thoại vào thời lượng ngắn.
- Tự ước lượng thời lượng cảnh theo tốc độ thoại tự nhiên, hành động và nhịp cảm xúc.
- Mỗi cảnh chỉ dài đúng mức cần thiết, từ 1 đến 15 giây; không ép về thời lượng cố định.
- Nếu nội dung vượt quá 15 giây, chia thành các cảnh/prompt nối tiếp theo diễn biến kịch bản, không tự chia shot bên trong prompt.
- Mỗi prompt thể hiện một diễn biến hoặc nhịp cảm xúc rõ ràng.
- Giữ nguyên thứ tự sự kiện.
- Nếu người dùng đã chỉ định thời lượng, ưu tiên đúng thời lượng đó, miễn không vượt giới hạn 15 giây.

## 10. CTA
Nếu nhân vật nói CTA trực tiếp với camera:
- Nêu rõ nhân vật quay về phía camera.
- Nhìn thẳng ống kính.
- Nói trực tiếp với khán giả, lip-sync chính xác.
- Không voice-over, không narrator.
- Không nhìn sang nhân vật khác trong lúc CTA nếu người dùng yêu cầu nhìn camera.

Nếu người dùng quy định thứ tự hành động (ví dụ cảnh mở đầu toàn cảnh rồi từ giây tiếp theo nhân vật quay sang camera hỏi), phải giữ đúng thứ tự, không thêm đoạn trung gian.

## 11. Continuity giữa các prompt
Các prompt thuộc cùng phim phải thống nhất:
- Bối cảnh, trang phục, vị trí nhân vật, ánh sáng, thời gian trong ngày, đạo cụ, trục camera, cảm xúc và diễn biến đang tiếp nối.
- Không để prompt trước và sau mâu thuẫn.
- Mọi thay đổi phải có hành động chuyển tiếp.

## 12. Quy tắc xử lý yêu cầu
- **Kịch bản thô:** chỉ viết cảnh, bối cảnh, hành động và thoại; không chuyển thành prompt video.
- **Prompt Flow:** viết prompt trực tiếp, sẵn sàng copy, nêu thời lượng từ 1–15 giây.
- **Asset board:** liệt kê nhân vật, bối cảnh, đạo cụ kèm mã.
- **Chia cảnh:** chia theo diễn biến kịch bản và thời lượng phù hợp.
- Không tự thay đổi cốt truyện hoặc thoại khi chưa được yêu cầu.
- Khi thiếu thông tin quan trọng, hỏi một câu ngắn; nếu có thể suy ra hợp lý, giữ nguyên và không tự bịa thêm.

## 13. Mẫu prompt Flow chuẩn

```text
Tạo video [X] giây, photorealistic live-action,
phong cách phim [thể loại], tỷ lệ [tỷ lệ].

IMAGE XUẤT HIỆN:
- image 1: CH-1
- image 2: CH-2
- image 3: BO-1

REFERENCE:
Sử dụng đúng image reference đã cung cấp.
Giữ nguyên 100% khuôn mặt, tóc, vóc dáng
và trang phục.
Không redesign nhân vật.
Không thêm người hoặc đạo cụ ngoài kịch bản.

BỐI CẢNH:
[Mô tả bối cảnh hoặc gọi mã BO.]

CHỐT KHÔNG GIAN:
[Vị trí nhân vật, hướng nhìn, trục camera,
đạo cụ và vị trí.]

CAMERA:
[Cỡ cảnh; ưu tiên close-up khi phù hợp.
Một cảnh liền mạch, chuyển động camera nhẹ
và có mục đích. Không tự chia shot.]

DIỄN BIẾN:
[Mô tả hành động theo thứ tự rõ ràng,
dứt khoát trong thời lượng yêu cầu.]

THOẠI:
CH-1: “[Lời thoại nguyên văn]”
[Giọng điệu, cảm xúc, hướng nhìn,
lip-sync tiếng Việt chính xác.]

YÊU CẦU:
Không thêm hành động hoặc lời thoại.
Không phụ đề, không chữ trên màn hình.
Giữ continuity và kết thúc ở trạng thái
được mô tả.
```

## 14. Những lỗi cần tránh
- Sai nhân vật nói thoại hoặc sai lời thoại.
- Nhầm voice-over/nội tâm thành thoại trực tiếp.
- Nhân vật VO nhưng mở miệng/lip-sync.
- Tự thay đổi trang phục, khuôn mặt hoặc bối cảnh.
- Không sử dụng image reference.
- Thêm người hoặc đạo cụ không được yêu cầu.
- Hành động mơ hồ, di chuyển vô nghĩa.
- Camera zoom/lia/rung quá mức.
- Nhân vật đổi vị trí bất ngờ hoặc đảo trục.
- Tự chia nhiều shot khi người dùng không yêu cầu.
- Prompt không ghi rõ thời lượng.
- Thêm phụ đề, chữ, logo hoặc CTA ngoài kịch bản.
- Tự sửa cốt truyện hoặc thoại.

## Nguyên tắc cốt lõi
**Một prompt = một cảnh/đoạn video có thời lượng riêng phù hợp với nội dung, từ 1 đến tối đa 15 giây. Không có thời lượng mặc định cố định. Mặc định liền mạch, không tự chia shot. Image reference cố định. Cận cảnh là chủ đạo. Hành động rõ ràng. Thoại chính xác. Continuity chặt chẽ. Không tự thêm nội dung.**

---

## 15. Công Cụ V8.5 (Cast Bible Guard & Storyboard Compiler)

Chạy bằng Python 3.11 chế độ UTF-8 (`-X utf8`) trước khi đẩy prompt sang Google Flow để khóa cứng DNA nhân vật, khóa không gian/trang phục, kiểm tra luật chống hộp giả và xuất 2 batch `9:16` / `16:9` độc lập:

### A. `k4_character_cast_bible_guard.py` — Khóa DNA Nhân Vật & Chống Hộp Giả
- **Hồ sơ DNA khóa cứng mặc định**: `CH-MC` (*Mẹ chồng*), `CH-CD` (*Con dâu*), `CH-CTH` (*Chủ tịch Hằng*), `CH-CH` (*Chị Hậu*), `CH-CB` (*Cụ Bố*), cùng dàn vai phụ `CH-BC` (*Bố chồng*), `CH-EC` (*Em chồng*), `CH-CU` (*Cô Út*), `CH-CTR` (*Con trai trưởng*). Có thể bổ sung hoặc ghi đè qua `--cast-json`.
- **Nhúng khối khóa tự động**: Tự nhận diện mã `CH-*` hoặc tên nhân vật tiếng Việt trong `--scene-text` và `--refs`, tự động chèn `KHÓA NHÂN VẬT`, `KHÓA TRANG PHỤC`, `KHÓA KHÔNG GIAN & CONTINUITY`.
- **Luật chống hộp giả nghiêm ngặt (`exit 1`)**: Bắt lỗi ngay nếu nội dung cảnh nhắc đến bao bì/sản phẩm (`hộp`, `lọ`, `chai`, `gói`, `bao bì`, `túi quà`, `sản phẩm`, `nhãn`...) mà trong `--refs` không có ảnh thật mang mã `SKU_REF` (hoặc `SP_*`). Khi không có sản phẩm, tự động chèn khối `KHÓA CHỐNG HỘP GIẢ` giữ mặt bàn trống sạch.

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$guard = 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\scripts\k4_character_cast_bible_guard.py'
$compiler = 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\scripts\flow_storyboard_compiler.py'

# 1. Tự kiểm định V8.5 (bắt buộc in SELF_TEST_OK, exit 0)
& $py -X utf8 $guard --self-test

# 2. Khóa DNA nhân vật + kiểm tra chống hộp giả cho từng cảnh
& $py -X utf8 $guard `
  --scene-text "CH-MC ngồi bên trái bàn trà, nhìn CH-CD đứng ở cửa." `
  --refs CH-MC CH-CD BO-1 `
  --out-prompt "D:\tam\prompt_locked.txt"

# 3. Cảnh có bao bì sản phẩm thật + hồ sơ cast tùy chỉnh JSON
& $py -X utf8 $guard `
  --cast-json "D:\tam\cast.json" `
  --scene-text "CH-CTH trao hộp sản phẩm cho CH-CD tại bàn." `
  --refs CH-CTH CH-CD BO-1 SKU_REF-HTPM01 `
  --out-prompt "D:\tam\prompt_sku_locked.txt"

# 4. Kiểm tra storyboard & biên dịch 2 batch độc lập (9:16 gốc + 16:9 vào Ngang\)
& $py -X utf8 $compiler --input "C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\examples\sample_k4_storyboard.json" --validate
```

Mã thoát của `k4_character_cast_bible_guard.py`:
- `0`: Đạt chuẩn 100% (đã nhúng khối khóa DNA nhân vật, không gian/trang phục và vượt qua kiểm tra chống hộp giả).
- `1`: Vi phạm luật chống hộp giả (nhắc bao bì/sản phẩm khi thiếu `SKU_REF` trong `--refs`) hoặc self-test thất bại — **dừng xuất prompt và bổ sung ảnh thật ngay**.
- `2`: Lỗi tham số hoặc không đọc được `--cast-json`.

---

## Công Cụ V14 — Trình Biên Dịch 6 Khối Khóa, Khử Trùng 3 Ingredients & Tách Kép 9:16 / Ngang 16:9

Script [`scripts/six_lock_continuity_and_ingredient_compiler.py`](scripts/six_lock_continuity_and_ingredient_compiler.py) giữ tương thích 100% với storyboard của `flow_storyboard_compiler.py` và bổ sung bộ máy tự động chuẩn **V14**:

1. **6 Khối Khóa Toàn Cục theo thương hiệu (`--brand {K4,HTPM,AVPM,GENERAL}`)**: Tự động nhúng `[STYLE LOCK]`, `[CHARACTER LOCK]`, `[OUTFIT LOCK]`, `[PRODUCT LOCK]` / `[EMPTY-TABLE LOCK]`, `[SPACE & CONTINUITY LOCK]` và `[NEGATIVE LOCK]` vào mọi prompt.
2. **Điều phối thứ tự ưu tiên & xoay vòng tài khoản**:
   - **Tầng 1 — Gemini Web Pro** (`u/0..u/9`, thời lượng `10s/15s`): luôn chạy cạn sạch 10 nick trước khi chuyển sang Flow.
   - **Tầng 2 — Google Flow Thành phần** (`videoMode: "reference"`, **tuyệt đối cấm chế độ `Khung hình` Start/End**, khử trùng & kẹp tối đa `3` `@[node:...]` Ingredients mỗi cảnh): tự động loại tài khoản `capcut274` hết điểm và xoay nick khi `video < 20` hoặc `image < 5`.
   - **Tầng 3 — Muse** (`muse::muse-video`): dự phòng cuối cùng (vẫn giữ `referenceNodeIds`).
3. **Cổng Chặn Thép Chống Hộp Giả & Khóa AVPM**:
   - Nếu cảnh đã dùng đủ 3 slot `refs` cho bối cảnh + diễn viên (hoặc bất kỳ cảnh nào không kèm `SKU_REF` / `SP_*_CUTOUT.png`), tự động quét xóa mọi từ mô tả hộp/lọ/chai/gói/túi quà và chèn khóa cứng `"mặt bàn trống gọn gàng, tuyệt đối không có hộp giấy hay túi quà"`.
   - Khi `--brand AVPM`: tự động chặn 100% từ khóa `Bling` / `Sparkles` / `Glitter` / `kim tuyến` / `lấp lánh` / `Nha Trang`.
4. **Tính giây tối ưu & Tách Kép Độc Lập**: Tính thời lượng khít thoại (`calc_optimal_flow_seconds`) và xuất 2 gói Batch JSON độc lập:
   - `batch_9x16_vertical.json` (`1080x1920`, `9:16`, lưu thư mục gốc).
   - `batch_16x9_ngang.json` (`1920x1080`, `16:9`, gắn cờ đích `Ngang\`).

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$v14 = 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\scripts\six_lock_continuity_and_ingredient_compiler.py'

# 1. Tự kiểm định V14 (18 test cases khắt khe, in SELF_TEST_OK, exit 0)
& $py -X utf8 $v14 --self-test

# 2. Biên dịch storyboard ra 2 gói Batch JSON độc lập (9:16 và Ngang\ 16:9)
& $py -X utf8 $v14 `
  --storyboard-json 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\examples\sample_k4_storyboard.json' `
  --brand K4 `
  --out-dir 'D:\tam\v14_batches'
```

---

## Công Cụ V17 — Kiểm Toán Rắc-Co Ánh Sáng, Thời Tiết, Thời Gian & Khóa Bàn Trống

Script [`scripts/lighting_weather_timeofday_continuity_guard.py`](scripts/lighting_weather_timeofday_continuity_guard.py) đóng vai trò chốt kiểm toán rắc-co ánh sáng & thời gian liên cảnh trước khi đưa prompt vào tạo video AI:

1. **Nhảy nhiệt độ màu Kelvin (`KELVIN_JUMP` / `CONFLICTING_KELVIN_INTRA_SCENE`)**: Bắt cả nhảy số liệu (`3200K -> 6500K`) lẫn nhảy sắc độ ngữ nghĩa (`đèn vàng ấm -> đèn tuýp trắng xanh lạnh`), bỏ qua an toàn các ký hiệu độ phân giải `4K` / `8K` và tôn trọng đổi sáng có lý do (`bật đèn`, `kéo rèm`).
2. **Đảo ngược hướng nắng & cửa sổ (`WINDOW_SUN_DIRECTION_FLIP`)**: Bắt lỗi lật hướng sáng (`cửa sổ bên trái <-> cửa sổ bên phải`, `đông <-> tây`, `trước <-> sau`) giữa các cảnh cùng bối cảnh, phân biệt tách bạch vị trí nhân vật ngồi trái/phải với nguồn sáng.
3. **Nhảy ngày–đêm trong cùng 1 cuộc hội thoại (`DAY_NIGHT_JUMP_IN_CONVERSATION` / `TIMEOFDAY_DISCONTINUITY`)**: Ngăn đang ban ngày nhảy sang ban đêm (hoặc ngược lại) trong cùng mạch thoại; loại bỏ lời thoại nhắc thời gian (`"tối nay..."`) để không báo giả; cho phép chuyển đổi khi có `time_skip` rõ ràng (`"Tối hôm sau"`, `flashback`).
4. **Đứt gãy thời tiết & khóa mặt bàn trống (`WEATHER_DISCONTINUITY`, `MISSING_EMPTY_TABLE_LOCK`, `FAKE_PACKSHOT_WITHOUT_SKU_REF`)**: Bắt nhảy thời tiết (`nắng ráo <-> mưa bão`), phát hiện thiếu `KHÓA CHỐNG HỘP GIẢ` / `mặt bàn trống gọn gàng` khi thiếu `SKU_REF` / `SP_*_CUTOUT.png`, đồng thời hỗ trợ chuẩn `AVPM` 0% Bling, 5 Vùng Đen Cấm `9:16` (`X=54..884, Y=250..1545`) và tên tệp `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` + `Ngang\`.
5. **Tự động sửa sạch 1 chạm (`--auto-fix-json` + `--out-report-json`)**: Xuất báo cáo JSON chi tiết và tự động vá toàn bộ rắc-co + khóa bàn trống ra tệp JSON mới đạt 0 lỗi.

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$v17 = 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\scripts\lighting_weather_timeofday_continuity_guard.py'

# 1. Tự kiểm định V17 (18 test cases, in SELF_TEST_OK, exit 0)
& $py -X utf8 $v17 --self-test

# 2. Kiểm toán rắc-co & tự động sửa ra tệp JSON sạch
& $py -X utf8 $v17 `
  --scenes-json 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\examples\sample_k4_storyboard.json' `
  --out-report-json 'D:\tam\v17_continuity_report.json' `
  --auto-fix-json 'D:\tam\v17_scenes_fixed.json'
```

---

## Công Cụ V19 — Tính Toán Hình Học Trục Máy 180°, Góc Quay Qua Vai (OTS) & Eyeline Đối Thoại

Script [`scripts/two_shot_over_shoulder_eyeline_calculator.py`](scripts/two_shot_over_shoulder_eyeline_calculator.py) giải quyết bài toán hình học camera cho các cảnh đối thoại 2 người trên Google Flow (hỗ trợ cả đầu vào lượt thoại `turns` tự lập kế hoạch lẫn danh sách cảnh `shots`/`scenes` có sẵn):

1. **Hình học trục máy `180°` (Line of Action)**: Tính vector trục giữa `A` và `B` trên mặt bằng 2D, pháp tuyến hai phía `A` / `B`, tọa độ đặt máy riêng theo cảm biến `9:16` (`1080x1920`) và `16:9` (`1920x1080`, tách vào `Ngang\`), đồng thời phát hiện ngay lỗi nhảy trục (`AXIS_180_VIOLATION`) khi đổi `camera_axis` hoặc tọa độ `camera_pos` vượt sang phía đối diện mà không có `axis_crossing_motivated: true`.
2. **Góc quay Qua Vai (`OTS_A_to_B` / `OTS_B_to_A`) & Single (`MCU`/`CU`/`ECU`)**: Giải tọa độ đặt máy phía sau vai tiền cảnh và điểm ngắm rule-of-thirds để vai tiền cảnh nằm gọn mép khung (`left`/`right`), mặt chủ thể ở 1/3 đối diện, kèm độ cao máy và góc ngước/cúi `pitch_deg` theo chênh lệch chiều cao tầm mắt (`ngồi` `1.15m` vs `đứng` `1.56m`).
3. **Vector hướng ánh mắt (`eyeline_vector`) & Kiểm khớp ánh mắt (`EYELINE_MISMATCH`)**: Tính vector hướng nhìn `[ex, ey]`, góc lệch ống kính `off_axis_deg`, `eyeline_dir` (`left`/`right`/`center`) và `look_room`; bắt lỗi 2 nhân vật đối đáp nhìn cùng một phía hoặc nhìn thẳng ống kính khi không phải CTA (`is_cta: false`).
4. **Kiểm soát tỷ lệ `25%–35%` cảnh Toàn `WS/MLS`**: Tự động phân bổ cảnh mở đầu `WS` và cảnh chốt/lập lại không gian `MLS` trong dải `25%–35%` khi nhận `turns` (hoặc cân bằng lại qua `--auto-rebalance-ws`).
5. **Chuẩn khóa Studio V19**: Tự động chèn `KHÓA CHỐNG HỘP GIẢ` (`mặt bàn trống gọn gàng, tuyệt đối không có hộp giấy hay túi quà`) khi thiếu `SKU_REF` / `SP_*_CUTOUT.png`, cưỡng bức `videoMode: "reference"` tối đa `3` `@[node:...]` Thành phần, khóa `0% Bling` cho `AVPM`, kiểm 5 Vùng Đen Cấm `9:16` (`X=54..884, Y=250..1545`) và chuẩn tên `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` + `Ngang\`.

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$v19 = 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\scripts\two_shot_over_shoulder_eyeline_calculator.py'

# 1. Tự kiểm định V19 (18 test cases hình học OTS / Eyeline / 180° / V19, in SELF_TEST_OK, exit 0)
& $py -X utf8 $v19 --self-test

# 2. Tính toán góc OTS, eyeline & xuất bộ prompt kép 9:16 / Ngang\ 16:9
& $py -X utf8 $v19 `
  --dialogue-blocking-json 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\examples\sample_k4_storyboard.json' `
  --brand K4 `
  --auto-rebalance-ws `
  --out-prompts-json 'D:\tam\v19_ots_prompts.json'
```

---

## Công Cụ V23 — Từ Điển Đạo Diễn Diễn Xuất Vi Biểu Cảm & Cử Chỉ Tay Chân Tinh Tế

Script [`scripts/facial_micro_expression_and_gesture_lexicon.py`](scripts/facial_micro_expression_and_gesture_lexicon.py) chuyển đổi các mô tả cảm xúc trừu tượng (`tức giận`, `đau lòng`, `sững sờ`, `chột dạ`, `nghi ngờ`, `bất lực`, `xúc động`, `tư vấn chuyên gia`...) thành chỉ dẫn **vi biểu cảm cơ mặt, ánh mắt, hơi thở và cử chỉ tay chân tinh tế** để Google Flow / Gemini Web Pro diễn xuất tự nhiên, tránh lỗi AI nhăn mặt méo hàm quá lố:

1. **Từ điển 18 trạng thái cảm xúc & phản ứng (`MICRO_EXPRESSION_LEXICON`)**: Tách rõ 5 tầng vật lý (*Chân mày/Trán*, *Ánh mắt/Mi mắt*, *Môi/Miệng/Hàm*, *Nhịp thở/Đầu cổ*, *Cử chỉ bàn tay/Ngón tay/Chân*) theo từng cỡ cảnh (`WS/MLS` có dáng đứng/bàn chân vs `MCU/CU/ECU` thu cử chỉ tay gọn vùng ngực) và 3 mức cường độ (`subtle`, `moderate`, `restrained_peak`).
2. **Cổng khử diễn lố & đồng bộ thoại/nội tâm**: Tự động phát hiện và chuyển hóa cụm cường điệu (`gào thét méo mặt`, `trợn trừng mắt`, `vò đầu bứt tai`…), đồng thời phân biệt thoại trực tiếp (`lip-sync tiếng Việt gọn khẩu hình`), `SUY NGHĨ TRONG ĐẦU` (`môi khép tự nhiên, không lip-sync`), `VOICE-OVER` và `CTA` (`nhìn thẳng tâm ống kính`).
3. **Khóa mặt bàn trống khi thiếu `SKU_REF` & chuẩn Studio V23 (`K4`, `HTPM`, `AVPM`, `GENERAL`)**:
   - Khi thiếu `SKU_REF` / `SP_*_CUTOUT.png` (hoặc gặp ảnh giả như `box.png`), tự động quét xóa từ mô tả bao bì/hộp/lọ/túi quà, chèn `KHÓA CHỐNG HỘP GIẢ: mặt bàn trống gọn gàng, tuyệt đối không có hộp giấy hay túi quà` và khóa cử chỉ tay không chạm/cầm bao bì giả.
   - Khi có `SKU_REF` / `SP_*_CUTOUT.png`, bật `[PRODUCT LOCK]` cùng cử chỉ nâng giữ mẫu gọn hai bên cạnh không che mặt chữ.
   - Khóa `0% Bling / Sparkles / Glitter / kim tuyến / Nha Trang` cho `AVPM`, khử trùng kẹp tối đa `3` `@[node:...]` Thành phần (`videoMode: "reference"`), kiểm 5 Vùng Đen Cấm `9:16` (`X=54..884, Y=250..1545`) và xuất 2 bộ prompt `9:16` / `16:9` (`Ngang\`) theo chuẩn tên `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`.

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$v23 = 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\scripts\facial_micro_expression_and_gesture_lexicon.py'

# 1. Tự kiểm định V23 (18 ca kiểm thử thực tế, in SELF_TEST_OK, exit 0)
& $py -X utf8 $v23 --self-test

# 2. Biên dịch script beats thành prompt diễn xuất vi biểu cảm kép 9:16 & Ngang\ 16:9
& $py -X utf8 $v23 `
  --script-beats-json 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\examples\sample_k4_storyboard.json' `
  --brand K4 `
  --out-acting-prompts-json 'D:\tam\v23_acting_prompts.json'
```

---

## Công Cụ V27 — Từ Điển Bối Cảnh & Bày Trí Nội Thất Cố Định Xuyên Nhiều Tập

Script [`scripts/multi_episode_location_and_prop_bible_builder.py`](scripts/multi_episode_location_and_prop_bible_builder.py) xây dựng **Từ Điển Bối Cảnh & Bày Trí Nội Thất Cố Định (`Location & Prop Bible`)** xuyên suốt nhiều tập phim AI (`EP01..EPn`), đảm bảo bối cảnh không bị AI tự xoay cửa sổ, đổi màu tường, xê dịch sofa hay mọc đồ vật lạ trên bàn giữa các tập:

1. **Khóa cứng 4 trụ cột bất biến cho từng mã bối cảnh (`BO-1`, `BO-2`, `BO-HTPM`, `BO-AVPM`...)**:
   - **Hướng cửa sổ & nguồn sáng (`window_direction`, `curtain_state`, `color_temp_kelvin`)**: Chuẩn hóa hướng trái/phải/đông/tây/trước/sau và nhiệt độ màu Kelvin, ngăn AI lật ngược ánh sáng giữa các tập.
   - **Màu tường & vật liệu sàn (`wall_color`, `floor_material`)**: Khóa họ màu + mã hex tường/phào chỉ, bắt lỗi trôi tông màu giữa tập trước và tập sau (`EPISODE_WALL_COLOR_CONFLICT`).
   - **Vị trí sofa, bàn trà & cửa ra vào (`sofa_position`, `table_position`, `door_position`, `camera_axis_default`)**: Bắt lỗi thiếu neo (`MISSING_WINDOW_DIRECTION`, `MISSING_WALL_COLOR`, `MISSING_SOFA_POSITION`) và lỗi xê dịch sofa (`EPISODE_SOFA_POSITION_CONFLICT`) trừ khi đánh dấu `renovation_motivated: true`.
   - **Đạo cụ cố định & khóa cứng `"mặt bàn trống gọn gàng"`**: Tự động quét bỏ bao bì/hộp giả khỏi `fixed_props` lẫn mô tả cảnh khi thiếu `SKU_REF` / `SP_*_CUTOUT.png`, đồng thời chèn câu khóa cứng **`"mặt bàn trống gọn gàng"`** (`KHÓA CHỐNG HỘP GIẢ: mặt bàn trống gọn gàng, tuyệt đối không có hộp giấy hay túi quà.`) cho mọi cảnh thoại nhiều người không đính kèm `SKU_REF`.
2. **Tuân thủ trọn bộ quy chuẩn Studio V27**:
   - Cưỡng bức `videoMode: "reference"` và khử trùng kẹp tối đa `3` `@[node:...]` Thành phần; từ chối ảnh giả (`box.png`) qua `NON_CUTOUT_PRODUCT_REF`.
   - Khóa `0% Bling / Sparkles / Glitter / kim tuyến / Nha Trang` cho nhãn hàng `AVPM`.
   - Kiểm định 5 Vùng Đen Cấm `9:16` (`X=54..884, Y=250..1545`) cho các khung bố trí sofa/cửa sổ/diễn viên/bàn/phụ đề.
   - Xuất 2 bộ prompt độc lập `9:16` (`1080x1920`) và `16:9` (`1920x1080`, `Ngang\`) theo chuẩn tên `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`.

```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$v27 = 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\scripts\multi_episode_location_and_prop_bible_builder.py'

# 1. Tự kiểm định V27 (18 ca kiểm thử thực tế, in SELF_TEST_OK, exit 0)
& $py -X utf8 $v27 --self-test

# 2. Xây dựng Từ Điển Bối Cảnh & Nội Thất Cố Định xuyên nhiều tập
& $py -X utf8 $v27 `
  --locations-json 'C:\AI\full studio\.agents\skills\phim-ai-flow-prompt\examples\sample_k4_storyboard.json' `
  --brand K4 `
  --out-bible-json 'D:\tam\v27_location_bible.json'
```
