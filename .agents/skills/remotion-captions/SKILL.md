---
name: remotion-captions
description: Transcribing, displaying and animating captions
version: 4.0.542
---

All captions must be processed in JSON. The captions must use the [`Caption`](https://www.remotion.dev/docs/captions/caption.md) type which is the following:

```ts
import type { Caption } from "@remotion/captions";
```

This is the definition:

```ts
type Caption = {
  text: string;
  startMs: number;
  endMs: number;
  timestampMs: number | null;
  confidence: number | null;
  pageBreakAfter?: boolean;
};
```

## Generating captions

To transcribe video and audio files to generate captions, load the [transcribe-captions.md](transcribe-captions.md) file for more instructions.

## Displaying captions

To display captions in your video, load the [display-captions.md](display-captions.md) file for more instructions.

## Importing captions

To import captions from a .srt file, load the [import-srt-captions.md](import-srt-captions.md) file for more instructions.

## Post-creation

After you're done, load this skill: Remotion Best Practices

If not already done, open the Remotion Studio, unless instructed otherwise.

## Công Cụ V7

- **Script**: [`scripts/remotion_word_glow_builder.py`](./scripts/remotion_word_glow_builder.py) — sinh component Remotion `.tsx` phụ đề **từng từ phát sáng giữ màu** (`Word-Glow Keep-Color`) chuẩn **Face-Safe & Box-Safe** trong vùng an toàn `9:16` (`1080×1920 @ 30fps`).
- **Quy chuẩn tích hợp sẵn**:
  - Từ đang đọc phóng nhẹ (`1.08×`) + quầng sáng mạnh; **từ đã đọc giữ nguyên màu nhấn** (không trả về trắng); mỗi trang tối đa 7 từ / 2 dòng, bề rộng dòng `<= 680px` không chạm cột nút `X = 886`.
  - Khung phụ đề khóa trong `Y ∈ [250..1545]` và nửa dưới `X ∈ [54..884]`; hàm `pickCaptionSlot(faceBox, avoidBoxes)` tự né mặt và các hộp sản phẩm/UI qua 4 slot an toàn (`lower` → `mid_lower` → `mid_center` → `upper`).
  - Hỗ trợ trực tiếp JSON kiểu `@remotion/captions` (`startMs`/`endMs`) hoặc Whisper (`start`/`end` giây, `segments[].words`), phân trang không chồng lấn kèm `Bidirectional Blur-Focus`.
- **Lệnh sử dụng & kiểm thử**:
  ```bash
  # Sinh component phụ đề từ JSON
  python -X utf8 scripts/remotion_word_glow_builder.py --words-json words.json --out-tsx ./src/WordGlowCaptions.tsx

  # Kiểm thử nội bộ (in SELF_TEST_OK)
  python -X utf8 scripts/remotion_word_glow_builder.py --self-test
  ```

