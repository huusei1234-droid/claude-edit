---
name: voice-studio-omnivoice-master
description: >-
  Bộ Kỹ Năng chuẩn V7 Tối Thượng điều phối hệ thống nhân bản giọng đọc Voice Studio
  (127.0.0.1:3900, hồ sơ chuẩn thương hiệu THANH THANH TVC id 78ef243f) và Căn lưới
  âm thanh Whisper: chuẩn hóa phát sóng -14.0 LUFS, tối ưu khởi động nhanh trên máy
  có ổ HDD (runtimeSpecsReady + Xet sequential write), lượng tử hóa mốc thoại lên
  lưới nhịp 24fps (0.25s = 6 frames) cho TVC HyperFrames và phát hiện/cắt sạch 100%
  cụm từ lặp 1-gram đến 5-gram kèm 25ms micro-fade chống đứt chữ cho Talking-Head.
---

# Voice Studio OmniVoice Master × Căn Lưới Âm Thanh Whisper (Chuẩn V7 Tối Thượng)

Kỹ năng này chuẩn hóa toàn bộ mắt xích **Giọng đọc AI (Voice Studio / OmniVoice)** và **Phân tích – Làm sạch – Căn lưới Whisper** trong hệ thống `Full Studio`, phục vụ đồng thời hai tuyến sản xuất chính:
1. **TVC Quảng Cáo Thương Mại (`24fps` HyperFrames)**: Nhân bản giọng **`THANH THANH TVC` (`78ef243f`)**, lượng tử hóa câu thoại lên lưới nhịp **`0.25s` (`6 frames @ 24fps`)**, phối âm chuẩn đài **`-14.0 LUFS`** cùng nhạc nền C-Major & 10 Studio SFX.
2. **Video Talking-Head / Chuyên Gia Ngồi Bàn (`30fps`)**: Quét `faster-whisper` word-timestamps, tự động phát hiện và cắt sạch **`100%` cụm lặp `1-gram` → `5-gram`** tại điểm lặng hơi thở kèm **`25ms` micro-fade** chống bụp tiếng & chống đứt âm tiết cuối (`EOF`).

---

## 1. Kiến Trúc Kết Nối Voice Studio (`127.0.0.1:3900`) & Hồ Sơ `THANH THANH TVC` (`78ef243f`)

### 1.1 Điểm cuối API & Dịch vụ cục bộ
- **Backend FastAPI (OpenAI-compatible)**: `http://127.0.0.1:3900/v1`
  - Tổng hợp giọng nói (TTS): `POST /v1/audio/speech` (`model: "omnivoice"`, `response_format: "wav"`).
  - Nhận dạng chữ & mốc từ (Whisper STT): `POST /v1/audio/transcriptions` (`model: "whisper-1"`, `language: "vi"`, `response_format: "verbose_json"`, `timestamp_granularities[]: "word"`).
- **Proxy CORS cho Infinity Studio Canvas**: `http://127.0.0.1:23210` (bắt buộc chạy khi kích hoạt node âm thanh từ Canvas để không bị chặn CORS).
- **Nguồn gói Portable**: `C:\AI\full studio\BO_KIEN_THUC_TVC_AI_PORTABLE\03_TAI_NGUYEN_DUNG_CHUNG\voice_profile_thanh_thanh_tvc\` (`78ef243f.MP3` + `profile_metadata.json`).

### 1.2 Thông Số Vàng Của Hồ Sơ `THANH THANH TVC`
| Tham số | Giá trị chuẩn | Ghi chú vận hành |
| :--- | :--- | :--- |
| `profile_name` | `THANH THANH TVC` | Giọng nữ TVC thương hiệu Hằng Thu Pharma / Dược mỹ phẩm |
| `profile_id` | **`78ef243f`** | ID chuẩn Portable Pack (lưu ý: alias cũ trên Canvas là `d00dc307`; series Đạo lý dùng `70afd348`) |
| `ref_audio_filename` | `78ef243f.MP3` | Cài vào `%APPDATA%\OmniVoice\voices\78ef243f.MP3` và `omnivoice.db` |
| `language` | `"vi"` | Khi gọi trực tiếp `backend.generate` dùng `"vi"` (trên node Canvas cũ từng cấu hình `audioLanguage: "en"` cho profile legacy) |
| `num_step` | `28` | Cân bằng tối ưu độ mượt phát âm & tốc độ render |
| `guidance_scale` | `2.0` | Giữ sát chất giọng gốc, không bị rè cơ khí |
| `speed` | **`1.04`** | Nhịp TVC hiện đại: lanh lẹ, rõ chữ, không rề rà |
| `seed` | **`2026`** | Cố định `torch.manual_seed(2026)` để đồng nhất âm sắc giữa mọi câu |

> **Cài đặt nhanh trên máy mới**: Chạy `C:\AI\full studio\BO_KIEN_THUC_TVC_AI_PORTABLE\05_SCRIPTS_TU_DONG_HOA\install_voice_profile_new_pc.py` sau khi mở Voice Studio lần đầu (hoặc đọc trực tiếp `78ef243f.MP3` từ gói Portable qua `template_synthesize_voiceover.py`).

### 1.3 Quy Tắc Chống Lỗi Khi Gọi OmniVoice
1. **Không nối node văn bản (`【Văn bản 1】`) vào node âm thanh trên Canvas**: Nhãn node sẽ bị ghép vào prompt khiến giọng đọc thừa `"Văn bản 1, văn bản 1"`. Luôn nhập lời đọc trực tiếp vào node âm thanh hoặc gọi API/Python backend.
2. **Chạy tuần tự 1 tiến trình sinh giọng**: Gọi đồng thời 2 tiến trình TTS cùng lúc sẽ làm treo backend/VRAM; nếu treo, khởi động lại sạch tiến trình Voice Studio trước khi chạy tiếp.
3. **Chuẩn hóa văn bản đầu vào TTS (tách riêng với Phụ đề)**:
   - Dùng dấu hai chấm cho mục liệt kê (`"Một: ..."`, `"Hai: ..."`).
   - Năm viết bằng chữ số (`2026`), các con số & phần trăm còn lại viết thành chữ tiếng Việt.
   - Chuyển thuật ngữ nước ngoài sang phiên âm dễ đọc (`HP` → `hép pê`, `NSAID` → `en sét`, `acid` → `a xít`, `HA` → `Hát Ây`, `collagen` → `col-la-gen`, `curcumin` → `cơ-cu-min`, `vitamin D3, K2` → `vi-ta-min Đê Ba, Ca Hai`). Phụ đề hiển thị giữ nguyên chính tả chuẩn.
   - Bỏ các dòng chú thích như `"Nguồn..."` khỏi lời đọc.
4. **Cắt âm thừa đầu/cuối của OmniVoice**: OmniVoice thường sinh `0.1–0.2s` tạp âm/khoảng lặng đầu đoạn. Bắt buộc cắt bằng ngưỡng biên độ `0.012` (hoặc `silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,areverse,...,areverse`), giữ đệm `35ms` đầu và `65ms` cuối.

---

## 2. Tối Ưu Khởi Động Nhanh Trên Máy Có Ổ HDD (`runtimeSpecsReady`)

Trên các máy lưu `.venv` hoặc kho model AI trên ổ cứng cơ (HDD), cơ chế kiểm tra khởi động mặc định của Electron (`voice-studio/electron/src/main/runtime-project.ts`) thường bị nghẽn cổ chai vì lệnh `runtimeDependenciesReady()` gọi `RUNTIME_IMPORT_PROBE` (`import fastapi, uvicorn, omnivoice, faster_whisper, sentencepiece, torch, torchaudio, torchvision`) với `timeout: 30_000ms`. Khi đọc lạnh từ HDD, việc nạp toàn bộ DLL PyTorch + CUDA dễ kéo dài `30–60 giây`, gây hết thời gian chờ và báo sai trạng thái chưa sẵn sàng.

Áp dụng **4 lớp tối ưu khởi động nhanh chuẩn V7** cho máy HDD:

1. **Preflight siêu nhẹ bằng `runtimeSpecsReady` (thay cho cold full-import)**:
   - Ưu tiên xác thực dấu phiên bản `.runtime-ready` (SHA-256 của `RUNTIME_SCHEMA` + `pyproject.toml` + `uv.lock`) cùng cấu trúc `.venv/pyvenv.cfg` và `python.exe`.
   - Khi cần kiểm tra gói Python trước lúc khởi động Uvicorn, dùng kiểm tra đặc tả nhẹ **`runtimeSpecsReady`** bằng `importlib.util.find_spec(...)` (không nạp binary C++/CUDA của `torch` vào RAM ở bước kiểm tra):
     ```python
     import importlib.util, sys
     REQUIRED = ("fastapi", "uvicorn", "omnivoice", "faster_whisper", "sentencepiece", "torch", "torchaudio", "torchvision")
     missing = [m for m in REQUIRED if importlib.util.find_spec(m) is None]
     sys.exit(0 if not missing else 1)
     ```
   - Bước `runtimeSpecsReady` hoàn thành trong **`< 1.5s`** ngay cả trên ổ HDD lạnh, chỉ chạy `RUNTIME_IMPORT_PROBE` đầy đủ sau bước cài mới hoặc khi người dùng bấm Repair.
2. **Khóa chế độ Offline & Trì hoãn nạp Model (`Lazy Load`)**:
   - Đặt `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `PYTHONNOUSERSITE=1` khi model đã có sẵn cục bộ để loại bỏ hoàn toàn độ trễ kiểm tra HuggingFace lúc khởi động.
   - Trì hoãn nạp trọng số model cho tới yêu cầu tạo giọng đầu tiên (rút ngắn cold start backend xuống `~1.5s–4s` trước khi Uvicorn mở cổng `:3900`).
3. **Bật chế độ ghi tuần tự cho đĩa HDD khi tải Model**:
   - Đặt `HF_XET_RECONSTRUCT_WRITE_SEQUENTIALLY=1` (`xet_hdd_sequential_write=True`) và giữ `HF_XET_HIGH_PERFORMANCE=0` để tránh ghi phân mảnh song song làm treo đầu đọc HDD.
4. **Hàng đợi kiểm tra sức khỏe trước khi gọi API & Ghi tạm trên ổ nội bộ nhanh**:
   - Uvicorn trên HDD cần `8–14s` ở lần khởi chạy đầu tiên; script tự động hóa phải poll `http://127.0.0.1:3900` với backoff trước khi gửi batch TTS.
   - Mọi bước xử lý `.wav`, tách đoạn, Whisper và render FFmpeg bắt buộc chạy trên ổ cứng nội bộ (`C:\AI\full studio` hoặc `D:\`), tuyệt đối không xử lý trung gian trực tiếp trên ổ mạng Google Drive `Z:\`.

---

## 3. Quy Trình Xử Lý & Chuẩn Hóa Voiceover Chuẩn Phát Sóng `-14.0 LUFS`

### 3.1 Chuỗi tiền xử lý PCM cho từng câu `.wav`
1. Chuẩn hóa đỉnh biên độ (`peak normalize`) về **`0.92`** (`-0.7 dBFS`).
2. Cắt lặng đầu/cuối ở ngưỡng biên độ `0.012`, giữ đệm **`35ms` đầu** và **`65ms` cuối**.
3. Áp dụng micro-fade trực tiếp trên PCM: **`fade_in = 25ms`**, **`fade_out = 45ms`** (hoặc `25ms` ở biên nối cắt từ lặp).
4. Xuất PCM 16-bit mono (`24,000 Hz` cho nhánh HyperFrames / `48,000 Hz` cho nhánh ghép video Final).

### 3.2 Chuỗi Lọc EQ Phát Sóng (`VO_FX_CHAIN`) & Chuẩn Hóa `-14.0 LUFS`
- **Bộ lọc EQ chuẩn đài**:
  - `Highpass @ 85 Hz` (`70 Hz` cho giọng Talking-Head nam/trầm): cắt sạch tiếng ù nền tần số thấp.
  - `Peaking @ 210 Hz, -1.8 dB, Q=1.1`: làm gọn tiếng ồm ngực.
  - `Peaking @ 3100 Hz, +1.8 dB, Q=1.0`: tăng độ nét phụ âm tiếng Việt khi nghe qua loa điện thoại.
  - `True Peak Limiter @ -1.0 dBTP` (hoặc `-1.2 dBTP` trong `loudnorm`).
- **Lệnh FFmpeg chuẩn hóa phát sóng `-14.0 LUFS`**:
  ```powershell
  ffmpeg -y -i voice_clean.wav `
    -af "highpass=f=85,equalizer=f=210:t=q:w=1.1:g=-1.8,equalizer=f=3100:t=q:w=1.0:g=1.8,loudnorm=I=-14.0:TP=-1.2:LRA=11" `
    -ar 48000 -ac 1 -c:a pcm_s16le voice_master_14lufs.wav
  ```
- **Lưu ý theo thể loại**:
  - **TVC Thương Mại (`24fps`)**: Xếp câu thoại so le bậc thang (`Checkerboard`) trên `Track 5` (câu lẻ) & `Track 6` (câu chẵn), `data-volume="1.30"` (`1.32` ở tên sản phẩm & CTA). Phối BGM 2 nửa cùng tông **C Major** (`bgm_warm_fretless.mp3` → `bgm_bright_riley.mp3`), khoét Voice Pocket `-3.6..-3.8 dB @ 2300–2400 Hz`, Dynamic Ducking `0.34–0.38` khi có thoại / `0.54–0.64` lúc nghỉ / `0.72–0.78` End-Card.
  - **Talking-Head Ngồi Bàn (`30fps`)**: `0% BGM`, giữ giọng sạch `-14.0 LUFS` + `3–5` `Tactile Micro-SFX` êm nhẹ (`volume = 0.16–0.18`).
  - **Bảo vệ đuôi âm thanh (`EOF Speech Cutoff`)**: Đảm bảo khoảng trống sau từ cuối cùng **`>= 0.15s`** (ngưỡng bắt buộc của `video_qc_gate.py` là `>= 0.12s`).

---

## 4. Căn Lưới Nhịp `24fps` (`0.25s` = 6 Frames) Cho TVC HyperFrames

Video sinh từ Google Flow (`Omni 1.2` / `Veo`) có tốc độ khung hình gốc **`24fps` (`24/1`)**. Để triệt tiêu hoàn toàn hiện tượng giật hình `3:2 pulldown`, đứng khung cuối và lệch nhịp chữ:

1. **Khóa dự án HyperFrames ở `24fps`**: Khai báo `data-fps="24"` trong `index.html` và `"fps": 24` trong `meta.json`.
2. **Đơn vị lượng tử chuẩn**:
   - Đơn vị tối thiểu: **`1 frame = 1/24s ≈ 0.041667s`**.
   - Lưới nhịp ưu tiên (Beat-Grid): **`0.25s = 6 frames`** (mọi điểm cắt cảnh & đầu/cuối câu thoại đều ưu tiên khớp bội số `0.25s`; nếu khe nghỉ giữa hai câu quá hẹp thì rơi về bội số chính xác `1/24s` mà tuyệt đối không cắt vào âm tiết).
3. **Công thức tính thời lượng từng cảnh TVC (`shot_duration_s`)**:
   - Cảnh nội dung chuẩn: `shot_dur_s = max(3.0, ceil((voice_dur_s + 0.62) * 4) / 4)` (luôn là bội số `0.25s` = `6 frames`).
   - Cảnh kết **End-Card (`CTA`)**: `shot_dur_s = max(5.25, ceil((voice_dur_s + 1.15) * 4) / 4)` (chừa `~0.9–1.15s` đuôi nhạc sau câu thoại cuối).
   - Điểm bắt đầu thoại trong cảnh: `voice_start_s = shot_start_s + 0.25` (chậm đúng 6 frames sau cú cắt để mở hình sạch).
   - Độ dài gợi ý sinh clip Google Flow: `recommended_flow_gen_s = ceil(shot_dur_s) + 1` (dư `>= 1.0s` để bỏ `data-media-start="0.25"` khung tĩnh đầu clip AI).

---

## 5. Cắt Sạch `100%` Từ Lặp (`1-gram` → `5-gram`) Bằng Whisper Cho Talking-Head

Khi tạo video Talking-Head `10s–15s` bằng AI (Gemini Web Pro / Flow) hoặc ghi âm nhiều lượt đọc ghép lại, giọng nói thường bị lặp cụm từ ở giữa câu hoặc lặp lại câu chốt cuối clip. Quy trình xử lý bắt buộc:

1. **Trích xuất Word-Timestamps bằng `faster-whisper` trong tiến trình con độc lập**:
   - Dùng `WhisperModel("deepdml/faster-whisper-large-v3-turbo-ct2", device="cpu", compute_type="int8")` (hoặc `"small"` khi xử lý lô nhanh), bật `language="vi"`, `word_timestamps=True`, `vad_filter=True`.
   - Xuất tệp JSON chứa mảng `words` (`[{"word": ..., "start": ..., "end": ...}]` hoặc `[{"w": ..., "s": ..., "e": ...}]`).
2. **Quét lặp đa cấp `5-gram → 4-gram → 3-gram → 2-gram → 1-gram`**:
   - Quét từ cụm dài nhất (`5-gram`) xuống cụm ngắn nhất (`1-gram`) để không chia mảnh một cụm lặp dài thành nhiều lỗi vụn.
   - Bảo vệ danh sách **từ láy / nhấn đôi tiếng Việt tự nhiên** (đồng bộ chuẩn `video_qc_gate.py`: `từ từ`, `đều đều`, `luôn luôn`, `rất rất`, `lăm lăm`, `nhiều nhiều`, `ngày ngày`, `đời đời`, `người người`, `ai ai`, `cười cười`, `khóc khóc`, `vừa vừa`) — không cắt nhầm tiếng Việt tự nhiên.
   - Xử lý trọn vẹn cả **lặp liền kề** (stutter/retake), **lặp có xen 1–2 từ đệm ngắn** (`ờ`, `à`, `ừ`, `nha`, `nhé`...), và **lặp liên hoàn 3 lần trở lên**.
3. **Xuất `keep_segments` kèm `25ms` micro-fade tránh đứt chữ & bụp tiếng**:
   - Đặt điểm cắt nằm gọn trong khoảng lặng hơi thở giữa từ giữ và từ bỏ (chừa đệm an toàn tới `35ms` hai đầu chữ được giữ để không cắt cụt phụ âm đầu/cuối).
   - Mọi phân đoạn trong `keep_segments` đều mang thông số **`fade_in_ms = 25.0`** và **`fade_out_ms = 25.0`** (`0.025s`), kèm chuỗi lệnh lọc FFmpeg ghép nối mượt (`atrim` + `afade` `25ms` + `loudnorm -14.0 LUFS`).
   - Với video có hình người nói (Talking-Head ngồi bàn), dùng `xfade=transition=fade:duration=0.08` kết hợp `acrossfade=d=0.08:c1=tri:c2=tri` tại khe lặng giữa hai `keep_segments` để không bị giật hình.
4. **Hậu kiểm `0%` từ lặp**: Chạy lại Whisper hoặc `video_qc_gate.py inspect` trên tệp thành phẩm sau cắt, xác nhận `repetitions = []` và `eof_cutoff = false`.

---

## 6. Công Cụ Chuẩn Hóa V7 (`scripts/vo_24fps_grid_and_de_repeat.py`)

Công cụ Python 3.11 thuần thư viện chuẩn (UTF-8, không phụ thuộc gói ngoài), nằm tại:
`C:\AI\full studio\.agents\skills\voice-studio-omnivoice-master\scripts\vo_24fps_grid_and_de_repeat.py`

### 6.1 Kiểm tra tự động công cụ (`--self-test`)
```powershell
$py = 'C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe'
$tool = 'C:\AI\full studio\.agents\skills\voice-studio-omnivoice-master\scripts\vo_24fps_grid_and_de_repeat.py'
& $py -X utf8 $tool --self-test
# Kết quả bắt buộc: SELF_TEST_OK
```

### 6.2 Cắt sạch từ lặp `1..5-gram` cho Talking-Head (`--strip-repeats`)
```powershell
& $py -X utf8 $tool `
  --words-json 'C:\du-an\whisper_words.json' `
  --strip-repeats `
  --out-json 'C:\du-an\vo_cleaned_plan.json'
```

### 6.3 Lượng tử hóa lưới `24fps` (`0.25s`) cho TVC HyperFrames (`--snap-24fps`)
```powershell
& $py -X utf8 $tool `
  --words-json 'C:\du-an\whisper_words.json' `
  --snap-24fps `
  --out-json 'C:\du-an\vo_24fps_grid.json'
```

### 6.4 Chạy gộp cả 2 pha (`--strip-repeats --snap-24fps`)
```powershell
& $py -X utf8 $tool `
  --words-json 'C:\du-an\whisper_words.json' `
  --strip-repeats `
  --snap-24fps `
  --out-json 'C:\du-an\vo_master_plan.json'
```

### 6.5 Định dạng JSON hỗ trợ & Cấu trúc đầu ra
- **Đầu vào (`--words-json`)**: Tự động nhận diện 4 định dạng Whisper phổ biến:
  1. `{"words": [{"word": "...", "start": 0.12, "end": 0.35}, ...]}` (VoiceStudio / OpenAI `verbose_json`).
  2. `{"words": [{"w": "...", "s": 0.12, "e": 0.35}, ...]}` (`clean_speech_and_rvm_all14.py` / `video_qc_gate.py`).
  3. `{"segments": [{"start": ..., "end": ..., "text": ..., "words": [...]}]}` (Whisper phân đoạn lồng nhau).
  4. `[{"word": "...", "start": ..., "end": ...}, ...]` (Mảng từ trực tiếp).
- **Đầu ra (`--out-json`)**:
  - `summary`: Tổng số từ, tổng số cụm lặp `1..5-gram` phát hiện, số cụm lặp còn lại sau cắt (`0`), thời lượng gốc & sau cắt, tổng thời lượng lưới `24fps`, thông số `fade_ms = 25.0`, `target_lufs = -14.0`.
  - `detected_repeats`: Danh sách chi tiết từng lỗi lặp (`ngram_size`, `type`, `phrase`, `first_span`, `repeat_span`, `drop_span`, `gap_sec`).
  - `keep_segments`: Danh sách khoảng giữ sạch `[src_start_s, src_end_s]` kèm `out_start_s`, `out_end_s`, `fade_in_ms: 25.0`, `fade_out_ms: 25.0`.
  - `cleaned_words`: Mảng word-timestamps đã chiếu lại lên dòng thời gian sạch (sẵn sàng nạp thẳng làm phụ đề).
  - `snapped_sentences`: Mảng từng câu thoại đã lượng tử hóa lên đúng bội số `1/24s` (ưu tiên lưới `0.25s` = `6 frames`), kèm khung `shot_grid` TVC (`shot_start_s`, `shot_end_s`, `shot_duration_s`, `shot_frames_24fps`, `recommended_flow_gen_s`, `hyperframes_track_index`).
  - `ffmpeg_audio_filter`: Chuỗi `-filter_complex` sẵn sàng cắt ghép, áp `25ms` micro-fade, EQ phát sóng và `loudnorm=I=-14.0:TP=-1.2:LRA=11`.

---

## 7. Checklist Nghiệm Thu Âm Thanh Trước Khi Giao Sang Hậu Kỳ / QC Gate
- [ ] Giọng TVC sử dụng đúng hồ sơ **`THANH THANH TVC` (`78ef243f`)**, `speed=1.04`, `seed=2026`, không có tạp âm thừa đầu đoạn hay lỗi đọc `"Văn bản 1"`.
- [ ] Máy ổ HDD đã áp dụng `runtimeSpecsReady` + `HF_HUB_OFFLINE=1` + `HF_XET_RECONSTRUCT_WRITE_SEQUENTIALLY=1`, không đọc/ghi tạm trực tiếp qua `Z:\`.
- [ ] Độ lớn tổng thể đạt **`-14.0 LUFS` (±0.5 LU)**, True Peak **`<= -1.2 dBTP`** (`-11.0 LUFS` riêng cho Ads chuyển đổi Y tế).
- [ ] `detected_repeats` sau bước cắt đạt **`0` lỗi lặp (`1-gram` đến `5-gram`)** và không cắt nhầm từ láy tự nhiên.
- [ ] `100%` biên cắt trong `keep_segments` có **`25ms` micro-fade** (`fade_in_ms=25.0`, `fade_out_ms=25.0`), không click/pop, không đứt âm tiết cuối (`eof_tail_sec >= 0.12s`).
- [ ] Mọi câu thoại & cảnh TVC HyperFrames đều khớp chính xác bội số **`1/24s`** (ưu tiên **`0.25s` = 6 frames**), End-Card `>= 5.25s`.
