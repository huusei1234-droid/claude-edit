---
name: hyperframes-registry
description: About 450 ready-made HyperFrames blocks and components installed as editable source - transitions, overlays, titles, kinetic type, captions, charts, map overlays, 3D, camera moves. Use it before hand-building any named visual (CRT scanlines, glitch, film grain, a chart); also for hyperframes add and catalog.
---

**Plugin installs:** Inside a HyperFrames plugin, follow [plugin execution rules](../hyperframes/references/plugin-installation.md).

**Usage beacon:** run `npx hyperframes events --skill=hyperframes-registry` once as this skill starts. It sends the skill's name with the CLI's usual telemetry (account-linked when signed in) and honours the opt-out.

# HyperFrames registry

Starting from an item is faster and usually better than writing the effect yourself, and an installed item is ordinary source in your project: change it, cut it down, restyle it.

## 0. Kho Offline `448/448` (`100%` Trọn Bộ Hiệu Ứng 3D, After Effects Motion & Final Cut Pro) Trong Full Studio — KHÔNG CẦN MẠNG

Trước khi gọi `npx hyperframes add` qua mạng, **LUÔN chép trực tiếp từ kho Offline đã tải sẵn `100%` toàn bộ `448` items của Registry** tại:
- Đường dẫn nội bộ: `d:/AI/full studio/BO_KIEN_THUC_TVC_AI_PORTABLE/03_TAI_NGUYEN_DUNG_CHUNG/fcp_hyperframes_pack/`
- Bảng tra cứu 9 nhóm: `00_DANH_MUC_HIEU_UNG_FINAL_CUT_HYPERFRAMES.md`, `XEM_TOAN_BO_448_HIEU_UNG_3D_AE_FCP.html` và `fcp_pack_manifest.json` (`31` 3D Three.js/Orbit/Isometric, `53` Shaders/Orbs/Particles, `100` After Effects SaaS UI & Motion, `77` Transitions, `8` Apple Liquid Glass, `68` Typography/Blur-Focus, `36` Lower-Thirds & Callouts, `40` Camera & Overlays, `35` Charts/Maps/Counters).
- **Lệnh chép Offline vào bất kỳ dự án HyperFrames nào** (tự động chép kèm mọi dependencies vào đúng `compositions/` và `compositions/components/`):
  ```powershell
  python "d:/AI/full studio/BO_KIEN_THUC_TVC_AI_PORTABLE/03_TAI_NGUYEN_DUNG_CHUNG/fcp_hyperframes_pack/copy_fcp_effect.py" "<project_dir>" cinematic-zoom whip-pan vfx-liquid-glass focus-blur-resolve lt-clean-bar
  ```
- **Kết hợp Typography**: Khi dùng các block/component chữ (`focus-blur-resolve`, `soft-blur-in`, `bottom-up-letters`, `lt-*`), luôn ưu tiên nhúng kèm bộ `39` font Tiếng Việt TVC & Chữ Gradient 5 điểm dừng tại `d:/AI/full studio/BO_KIEN_THUC_TVC_AI_PORTABLE/03_TAI_NGUYEN_DUNG_CHUNG/fonts_tvc_vi/` (`fonts-tvc-vi.css` + `gradient-text-presets.css`).

Chỉ chạy `npx hyperframes add <name>` bên dưới khi cần một item ngoài danh sách `229` hiệu ứng đã lưu sẵn.

## Find and install

There is no `hyperframes registry` command; searching is `catalog`, installing is `add`.

```bash
npx hyperframes catalog --query "<what the beat should do, in English>" --json
npx hyperframes add <name> --json        # prints the written files and the mount snippet
```

- Query in English even when the video is not: the catalog is indexed in English, and another script returns `No searchable words in query`, which is not a gap.
- Search is local and sends nothing. The default `words` tier only finds items that reuse your words; `--on-device` ranks by meaning after a one-time ~33 MB download. Offer that download and let the person decide; never enable it silently. The `--json` envelope names the tier that answered.
- Narrow with `--type block|component` and `--tag <tag>`. `add <tag>` installs every block with that tag; dependencies install first. `add` needs the network even for an item installed before; search works offline from the cached manifest.
- Nothing fits: report it before you hand-build, on either tier. `catalog --query` prints the line pre-filled (`report_gap` in `--json`): `npx hyperframes feedback --search-miss "<query>" --wanted "<the move you needed>" --tier <tier>`. Describe the effect, not an item name you imagined.

Tiers, `dropped` and `unindexed`, stale indexes, offline behaviour: `references/search.md`.

## What's in it

| Blocks: a scene with its own timeline | Examples |
| --- | --- |
| Transitions | `beat-freeze-cut`, `chromatic-radial-split`, `cinematic-zoom` |
| Overlays and lower thirds | `camcorder-hud`, `editorial-flash-overlay`, `lt-clean-bar` |
| Title cards and kinetic type | `canopy-part-title`, `code-slice-hero` |
| Social, chat and UI cards | `ai-chat-reveal`, `chatgpt-exchange` |
| Code, charts, data and maps | `code-diff`, `bar-chart-race`, `data-chart` |
| 3D, shader and backgrounds | `app-showcase`, `aurora`, `blob` |

| Components: a snippet merged into your scene | Examples |
| --- | --- |
| Motion primitives and text effects | `agent-cursor`, `blur-in`, `bottom-up-letters` |
| Caption styles | `caption-clip-wipe`, `caption-editorial-emphasis` |
| Camera moves | `camera-shake`, `camera-scan-gate` |
| Product demo and UI props | `before-after-wipe`, `browser-device-stage` |
| Textures, particles and effects | `ascii-render-pass`, `grain-overlay` |

## Wiring

- **Block**: installs to `compositions/<name>.html`. Mount it with `data-composition-src`, `data-composition-id` matching the block's own id, `data-start` and the `data-duration` you need; the snippet `add` prints is the starting point. `references/wiring-blocks.md`.
- **Component**: installs to `compositions/components/<name>.html`. Copy its markup, `<style>` and script into your scene, and follow its comment block if it hooks into your timeline. `references/wiring-components.md`.
- Take the largest unit that fits, then edit it. Keep an installed item's ids prefixed as they are, so two items can't collide.
- An item keeps its own variables; set them for one mount with `data-variable-values` on its host (`add --vars '{"title":"…"}'` writes that), and point its colour and font variables at your brand's.
- Beat-synced blocks take hit times from `npx hyperframes beats --json`: the beat times minus the mount's `data-start`.
- Install paths come from `hyperframes.json` (`references/install-locations.md`).

## Contributing

Authoring a new block or component for an upstream PR: `references/contributing.md`, starter templates in `references/templates.md`, quality bar in `references/component-quality-bar.md`.

## Công Cụ V7 — Bộ Tra Cứu Kho Offline 448 Hiệu Ứng (`offline_pack_finder.py`)

Công cụ `scripts/offline_pack_finder.py` quét trực tiếp kho offline tại `C:\AI\full studio\BO_KIEN_THUC_TVC_AI_PORTABLE\03_TAI_NGUYEN_DUNG_CHUNG\fcp_hyperframes_pack` (`fcp_pack_manifest.json` + `registry_metadata/`, gồm **`448` items**: `210` blocks, `238` components chia 9 nhóm; kèm bản sao dự phòng `scripts/offline_pack_catalog_snapshot.json` và danh mục nhúng sẵn trong script khi chạy trên máy chưa tải pack).

- **Tìm Top 5 hiệu ứng theo mô tả tiếng Việt hoặc tiếng Anh**:
  ```powershell
  C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe -X utf8 "C:\AI\full studio\.agents\skills\hyperframes-registry\scripts\offline_pack_finder.py" --query "chữ vàng ánh kim quét sáng cho cảnh hook TVC" --top 5
  ```
- **Gợi ý nhanh theo preset cảnh TVC / Talking-Head (`--scene`) & khung hình (`--orientation`)**:
  ```powershell
  C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe -X utf8 "C:\AI\full studio\.agents\skills\hyperframes-registry\scripts\offline_pack_finder.py" --scene product --orientation vertical --top 5
  ```
- **Lọc theo 1 trong 9 nhóm (`--category 01..09` hoặc alias `glass`, `3d`, `lower-third`, `chart`...) & xem toàn bộ danh mục**:
  ```powershell
  C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe -X utf8 "C:\AI\full studio\.agents\skills\hyperframes-registry\scripts\offline_pack_finder.py" --query "thẻ kính" --category 02 --top 5
  C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe -X utf8 "C:\AI\full studio\.agents\skills\hyperframes-registry\scripts\offline_pack_finder.py" --list-categories
  ```
- **Chạy kiểm thử tự động (`--self-test`)**:
  ```powershell
  C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe -X utf8 "C:\AI\full studio\.agents\skills\hyperframes-registry\scripts\offline_pack_finder.py" --self-test
  ```
- Kết quả trả về kèm sẵn lệnh `copy_fcp_effect.py` để chép ngay các hiệu ứng gợi ý cùng dependencies vào dự án HyperFrames mà không cần Internet.
