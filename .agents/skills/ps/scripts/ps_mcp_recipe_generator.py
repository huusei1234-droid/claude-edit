# -*- coding: utf-8 -*-
"""
ps_mcp_recipe_generator.py — V7 (Photoshop-MCP-IMT payload generator)

Sinh chuỗi lệnh JSON chuẩn cho Photoshop MCP Server (ps_get_state / ps_batch / ps_recipe /
ps_execute_script / ps_save_document / ps_export_frame) theo 3 công thức:

  select-and-harmonize      Tách chủ thể (recipe remove_background) + đặt ảnh SKU cutout thật,
                            rasterize -> Harmonize (UI, tốn credit, hỏi người dùng trước) kèm
                            phương án dự phòng scripted (UXP neural_filter / photo filter + bóng đổ).
  commercial-poster-4layer  Poster thương mại 4 tầng có tên: 01_BG_PLATE, 02_SKU_CUTOUT_REAL,
                            03_LIGHT_SHADOW, 04_HEADLINE (chữ nằm trong vùng an toàn 9:16).
  eye-safe-retouch          Retouch da nhẹ (enhance_portrait low, opacity 22–28%) + khóa vùng bảo vệ
                            100% đôi mắt/mí/bọng mắt cười/chân mày `eye_socket_guard` bằng layer mask.

Mọi công thức đều: lưu bản backup .psd trước khi sửa, gắn sRGB IEC61966-2.1, xuất .PSD đa tầng
bằng ps_save_document {path, format:"PSD"} (lưu bản sao) và KHÔNG BAO GIỜ gọi close_document /
flatten / merge trên tài liệu đang mở của người dùng.

Ví dụ:
  python -X utf8 ps_mcp_recipe_generator.py --recipe eye-safe-retouch --doc-size 3000x4000 \
      --eye-box 900,1500,1350,1700 --eye-box 1650,1500,2100,1700 --out-json D:/tmp/retouch.json
  python -X utf8 ps_mcp_recipe_generator.py --recipe commercial-poster-4layer \
      --sku-cutout "D:/brand/SP_LTPLUS_CUTOUT.png" --headline "SÁNG DA 7 NGÀY" --out-json poster.json
  python -X utf8 ps_mcp_recipe_generator.py --self-test

Tên operation dựa theo references/ của skill `ps` (Photoshop 2026, IMT). Trước phiên đầu tiên
hãy chạy `ps_catalog` một lần để đối chiếu tham số (bước `catalog_preflight` đã có sẵn trong plan).
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import io
import json
import os
import re
import shutil
import sys
import tempfile
from typing import Any

SCHEMA = "ps-mcp-recipe/v7"
RECIPES = ("select-and-harmonize", "commercial-poster-4layer", "eye-safe-retouch")
SRGB_PROFILE = "sRGB IEC61966-2.1"
FORBIDDEN_OPS = {"close_document", "flatten_image", "merge_visible", "merge_layers", "close_all_documents"}

# Vùng an toàn TikTok × Reels cho 1080x1920 (GEMINI.md §7 / safe_zone_9x16.py)
SAFE_9x16 = {"top": 248, "bottom": 1548, "left": 54, "right_upper": 1024,
             "right_lower": 884, "lower_from_y": 860, "max_bottom_edge": 1545}

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # pragma: no cover
        pass


# --------------------------------------------------------------------------- helpers
def _norm_path(p: str) -> str:
    """Đường dẫn tuyệt đối, dấu '/' (Photoshop trên Windows chấp nhận, JSON không phải escape)."""
    return os.path.abspath(os.path.expanduser(p)).replace("\\", "/")


def _parse_size(text: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*", text or "")
    if not m:
        raise argparse.ArgumentTypeError(f"kích thước phải dạng WxH, nhận được: {text!r}")
    w, h = int(m.group(1)), int(m.group(2))
    if w < 16 or h < 16 or w > 30000 or h > 30000:
        raise argparse.ArgumentTypeError(f"kích thước ngoài phạm vi 16..30000: {text!r}")
    return w, h


def _parse_box(text: str) -> tuple[int, int, int, int]:
    parts = [p.strip() for p in (text or "").split(",")]
    if len(parts) != 4 or not all(re.fullmatch(r"-?\d+", p) for p in parts):
        raise argparse.ArgumentTypeError(f"box phải dạng left,top,right,bottom: {text!r}")
    l, t, r, b = (int(p) for p in parts)
    if r <= l or b <= t:
        raise argparse.ArgumentTypeError(f"box rỗng (right<=left hoặc bottom<=top): {text!r}")
    return l, t, r, b


def _parse_rgb(text: str) -> tuple[int, int, int]:
    parts = [p.strip() for p in (text or "").split(",")]
    if len(parts) != 3 or not all(re.fullmatch(r"\d+", p) for p in parts):
        raise argparse.ArgumentTypeError(f"RGB phải dạng R,G,B: {text!r}")
    rgb = tuple(int(p) for p in parts)
    if any(c < 0 or c > 255 for c in rgb):
        raise argparse.ArgumentTypeError(f"giá trị RGB phải trong 0..255: {text!r}")
    return rgb  # type: ignore[return-value]


def _op(operation: str, **args: Any) -> dict:
    if operation in FORBIDDEN_OPS:
        raise ValueError(f"operation bị cấm trong V7 (không đóng/flatten tài liệu người dùng): {operation}")
    return {"operation": operation, "args": args}


def _call(tool: str, note: str = "", **args: Any) -> dict:
    d: dict[str, Any] = {"tool": tool, "args": args}
    if note:
        d["note"] = note
    return d


class Plan:
    """Gom các ps_do liên tiếp thành 1 ps_batch {ops, stopOnError:true}; các tool khác giữ nguyên thứ tự."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self._pending: list[dict] = []
        self._pending_label = ""

    def ops(self, label: str, *ops: dict) -> None:
        if self._pending and self._pending_label != label:
            self.flush()
        self._pending_label = label
        self._pending.extend(ops)

    def flush(self) -> None:
        if not self._pending:
            return
        if len(self._pending) == 1:
            o = self._pending[0]
            self.calls.append({"tool": "ps_do", "label": self._pending_label,
                               "args": {"operation": o["operation"], "args": o["args"]}})
        else:
            self.calls.append({"tool": "ps_batch", "label": self._pending_label,
                               "args": {"ops": list(self._pending), "stopOnError": True}})
        self._pending, self._pending_label = [], ""

    def add(self, call: dict, label: str = "") -> None:
        self.flush()
        if label:
            call = {**call, "label": label}
        self.calls.append(call)

    def done(self) -> list[dict]:
        self.flush()
        for i, c in enumerate(self.calls, 1):
            c["step"] = i
        return self.calls


# --------------------------------------------------------------------------- shared blocks
def _preflight(plan: Plan) -> None:
    plan.add(_call("ps_get_state", "Phải có hasDocument=true; ghi lại document.id để truyền document_id khi nhiều tab."),
             "state")
    plan.add(_call("ps_get_layers", "Tên layer là handle cho mọi layer_name."), "state")
    plan.add(_call("ps_catalog", "Một lần mỗi phiên: đối chiếu tên operation/tham số trước khi chạy batch."),
             "catalog_preflight")


def _backup(plan: Plan, out_psd: str) -> str:
    backup = re.sub(r"\.psd$", "", out_psd, flags=re.I) + "_backup.psd"
    plan.add(_call("ps_save_document", "Backup bản sao trước mọi bước phá huỷ/generative; tài liệu gốc vẫn mở.",
                   path=backup, format="PSD"), "safety_backup")
    return backup


SRGB_SCRIPT = (
    "var d = app.activeDocument;"
    " if (d.mode != DocumentMode.RGB) { d.changeMode(ChangeMode.RGB); }"
    " if (d.colorProfileName != '" + SRGB_PROFILE + "') {"
    " d.convertProfile('" + SRGB_PROFILE + "', Intent.RELATIVECOLORIMETRIC, true, false); }"
    " return d.colorProfileName;"
)


def _srgb_and_save(plan: Plan, out_psd: str, preview_png: str) -> None:
    plan.add(_call("ps_execute_script",
                   f"Gắn hồ sơ màu {SRGB_PROFILE} (không flatten: convertProfile giữ nguyên các layer). "
                   "Kết quả trả về phải đúng tên profile.",
                   script=SRGB_SCRIPT, timeout_ms=120000), "color_profile_srgb")
    plan.add(_call("ps_get_layers", "Xác minh layer đã đặt tên, visible, mask đúng trước khi lưu."), "verify_values")
    plan.add(_call("ps_save_document",
                   "Xuất .PSD đa tầng dạng bản sao (path mới). KHÔNG close_document: tài liệu người dùng vẫn mở.",
                   path=out_psd, format="PSD"), "export_psd_layered")
    plan.add(_call("ps_export_frame", "Ảnh xem nhanh để soi bằng mắt (QC).", path=preview_png), "verify_picture")


# --------------------------------------------------------------------------- eye guard
def eye_guard_boxes(doc_w: int, doc_h: int, eye_boxes: list[tuple[int, int, int, int]] | None
                    ) -> tuple[list[dict], bool]:
    """Mở rộng hộp mắt để phủ cả chân mày (lên 70% chiều cao mắt) và bọng mắt cười (xuống 45%),
    ngang thêm 18% mỗi bên. Không có --eye-box -> ước lượng chân dung chính diện (estimated=True)."""
    estimated = not eye_boxes
    if estimated:
        ey0, ey1 = int(doc_h * 0.36), int(doc_h * 0.45)
        eye_boxes = [(int(doc_w * 0.26), ey0, int(doc_w * 0.47), ey1),
                     (int(doc_w * 0.53), ey0, int(doc_w * 0.74), ey1)]
    out = []
    for (l, t, r, b) in eye_boxes:
        w, h = r - l, b - t
        gl = max(0, int(l - 0.18 * w))
        gr = min(doc_w, int(r + 0.18 * w))
        gt = max(0, int(t - 0.70 * h))      # chân mày
        gb = min(doc_h, int(b + 0.45 * h))  # bọng mắt cười / nếp mí dưới
        out.append({"left": gl, "top": gt, "right": gr, "bottom": gb,
                    "source_eye_box": [l, t, r, b]})
    return out, estimated


def _eye_guard_ops(plan: Plan, guards: list[dict], target_layer: str, feather_px: int) -> None:
    ops = []
    for i, g in enumerate(guards):
        ops.append(_op("select_rectangle", left=g["left"], top=g["top"], right=g["right"], bottom=g["bottom"],
                       mode="replace" if i == 0 else "add"))
    ops.append(_op("feather_selection", pixels=feather_px))
    ops.append(_op("save_selection", channel_name="eye_socket_guard"))
    ops.append(_op("get_selection_bounds"))
    # Lớp retouch hiện ở MỌI NƠI trừ vùng mắt: đảo vùng chọn, chọn target_layer rồi tạo mask
    ops.append(_op("invert_selection"))
    ops.append(_op("select_layer_by_name", name=target_layer))
    ops.append(_op("create_layer_mask", layer_name=target_layer))
    plan.ops("eye_socket_guard", *ops)


# --------------------------------------------------------------------------- recipes
def recipe_select_and_harmonize(a: argparse.Namespace, plan: Plan, warnings: list[str]) -> dict:
    _preflight(plan)
    _backup(plan, a.out_psd)
    plan.add(_call("ps_recipe", "Tách chủ thể ảnh gốc: tự mở khoá Background, native Remove Background -> Select "
                   "Subject -> Color Range; đổi tên layer «Subject». Không tiền xử lý.",
                   name="remove_background", args={"feather_px": a.feather, "use_generative": False}),
             "subject_cutout")
    ui_steps = []
    if a.sku_cutout:
        plan.ops("place_sku_real",
                 _op("place_image", filePath=a.sku_cutout, x=a.sku_x, y=a.sku_y),
                 _op("rename_layer", name="SKU_CUTOUT_REAL"),
                 _op("rasterize_layer"),  # Harmonize chỉ chạy trên pixel layer (place_image tạo Smart Object)
                 _op("select_layer_by_name", name="SKU_CUTOUT_REAL"))
        harmonize_target = "SKU_CUTOUT_REAL"
    else:
        plan.ops("select_subject_layer", _op("select_layer_by_name", name="Subject"))
        harmonize_target = "Subject"
    plan.add(_call("ps_save_document", "Checkpoint trước bước tốn credit (undo không hoàn credit).",
                   path=re.sub(r"\.psd$", "", a.out_psd, flags=re.I) + "_pre_harmonize.psd", format="PSD"),
             "checkpoint_pre_credit")
    ui_steps.append({
        "id": "harmonize_ui",
        "requires_user_consent": True,
        "spends_credits": "Firefly generative credits (xem references/retouch.md)",
        "target_layer": harmonize_target,
        "click_path": "Contextual Task Bar -> Harmonize -> chọn 1 biến thể (Window › Contextual Task Bar nếu ẩn)",
        "verify": "ps_get_layers thấy layer kết quả Harmonize, rồi ps_export_frame",
    })
    fallback = [
        _call("ps_do", "Chỉ khi UXP bridge bật: Neural Filter harmonization (bản beta cũ, chưa kiểm chứng live).",
              operation="neural_filter", args={"filter": "harmonize", "layer_name": harmonize_target}),
        {"tool": "ps_batch", "args": {"stopOnError": True, "ops": [
            _op("select_layer_by_name", name=harmonize_target),
            _op("apply_photo_filter", red=236, green=138, blue=0, density=12, preserve_luminosity=True),
            _op("adjust_curves", preset="auto_tone"),
            _op("select_layer_by_name", name=harmonize_target),
            _op("apply_layer_style", style="drop_shadow", red=0, green=0, blue=0, opacity=38,
                size=28, distance=14, angle=120),
        ]}, "note": "Dự phòng 0 credit khi generative_unavailable / người dùng từ chối: ấm nhẹ + auto tone + bóng đổ."},
    ]
    _srgb_and_save(plan, a.out_psd, a.preview_png)
    return {"ui_steps": ui_steps, "fallback_if_no_harmonize": fallback, "harmonize_target_layer": harmonize_target}


def _headline_box(canvas_w: int, canvas_h: int, warnings: list[str]) -> dict:
    """Hộp chữ tiêu đề nằm trọn vùng trắng an toàn (9:16) — dùng dải trên [248..860] để không đụng cột nút phải."""
    sx, sy = canvas_w / 1080.0, canvas_h / 1920.0
    is_vertical = canvas_h > canvas_w
    if is_vertical:
        left = int(SAFE_9x16["left"] * sx) + int(26 * sx)
        right = int(SAFE_9x16["right_lower"] * sx)          # bảo thủ: luôn <= 884 kể cả nửa trên
        top = int((SAFE_9x16["top"] + 60) * sy)
        height = int(300 * sy)
    else:
        left, right = int(canvas_w * 0.08), int(canvas_w * 0.92)
        top, height = int(canvas_h * 0.10), int(canvas_h * 0.22)
    box = {"x": left, "y": top, "box_width": right - left, "box_height": height}
    ok = safe_zone_ok(canvas_w, canvas_h, left, top, right, top + height)
    if not ok:
        warnings.append("Hộp tiêu đề chạm vùng cấm 9:16 — kiểm tra lại canvas.")
    box["safe_zone_9x16_ok"] = ok
    return box


def safe_zone_ok(cw: int, ch: int, l: int, t: int, r: int, b: int) -> bool:
    if ch <= cw:
        return l >= 0 and t >= 0 and r <= cw and b <= ch
    sx, sy = cw / 1080.0, ch / 1920.0
    if l < SAFE_9x16["left"] * sx or t < SAFE_9x16["top"] * sy or b > SAFE_9x16["max_bottom_edge"] * sy:
        return False
    limit_r = SAFE_9x16["right_lower"] if b > SAFE_9x16["lower_from_y"] * sy else SAFE_9x16["right_upper"]
    return r <= limit_r * sx


def recipe_commercial_poster(a: argparse.Namespace, plan: Plan, warnings: list[str]) -> dict:
    cw, ch = a.canvas
    plan.add(_call("ps_get_state", "Ghi lại document.id tài liệu người dùng — sẽ KHÔNG bị đóng hay sửa."), "state")
    plan.add(_call("ps_catalog", "Đối chiếu tham số create_document / create_layer / fill_layer.",
                   category="layer"), "catalog_preflight")
    plan.ops("new_poster_document",
             _op("create_document", width=cw, height=ch, resolution=72, name=a.doc_name,
                 color_mode="RGB", fill="white"))
    plan.add(_call("ps_get_state", "create_document chuyển tab: lấy document.id mới, truyền document_id cho các bước sau."),
             "state_new_doc")
    bg = a.bg_rgb
    plan.ops("layer_01_bg",
             _op("create_layer", name="01_BG_PLATE"),
             _op("select_layer_by_name", name="01_BG_PLATE"),
             _op("fill_layer", red=bg[0], green=bg[1], blue=bg[2]))
    sku_w = int(cw * 0.62)
    sku_x, sku_y = (cw - sku_w) // 2, int(ch * 0.40)
    if a.sku_cutout:
        plan.ops("layer_02_sku_real",
                 _op("place_image", filePath=a.sku_cutout, x=sku_x, y=sku_y),
                 _op("rename_layer", name="02_SKU_CUTOUT_REAL"),
                 _op("select_layer_by_name", name="02_SKU_CUTOUT_REAL"),
                 _op("fit_layer_to_document"),
                 _op("scale_layer", percent=62))
    else:
        warnings.append("Thiếu --sku-cutout: tầng 02 để trống placeholder — CẤM dùng hộp trống chữ/sai SKU khi bàn giao.")
        plan.ops("layer_02_sku_placeholder", _op("create_layer", name="02_SKU_CUTOUT_REAL"))
    plan.ops("layer_03_light_shadow",
             _op("select_layer_by_name", name="02_SKU_CUTOUT_REAL"),
             _op("apply_layer_style", style="drop_shadow", red=0, green=0, blue=0, opacity=42,
                 size=36, distance=18, angle=120),
             _op("create_layer", name="03_LIGHT_SHADOW"),
             _op("select_layer_by_name", name="03_LIGHT_SHADOW"),
             _op("fill_layer", red=128, green=128, blue=128),
             _op("set_layer_blend_mode", blendMode="SOFTLIGHT"),
             _op("set_layer_opacity", opacity=55))
    box = _headline_box(cw, ch, warnings)
    plan.ops("layer_04_headline",
             _op("create_text_layer", text=a.headline, x=box["x"], y=box["y"], fontSize=a.font_size,
                 fontName=a.font_name, kind="paragraph", box_width=box["box_width"],
                 box_height=box["box_height"], alignment="center", red=255, green=212, blue=0),
             _op("rename_layer", name="04_HEADLINE"),
             _op("select_layer_by_name", name="04_HEADLINE"),
             _op("apply_layer_style", style="stroke", red=0, green=0, blue=0, opacity=100, size=4))
    _srgb_and_save(plan, a.out_psd, a.preview_png)
    return {"layers": ["01_BG_PLATE", "02_SKU_CUTOUT_REAL", "03_LIGHT_SHADOW", "04_HEADLINE"],
            "headline_box": box, "canvas": [cw, ch],
            "ui_steps": [{"id": "font_check", "requires_user_consent": False,
                          "note": "font_not_found -> ps_do list_fonts, chọn PostScript name có đủ dấu tiếng Việt."}]}


def recipe_eye_safe_retouch(a: argparse.Namespace, plan: Plan, warnings: list[str]) -> dict:
    _preflight(plan)
    plan.add(_call("ps_do", "Lấy kích thước thật để kiểm tra hộp mắt.", operation="get_document_info", args={}),
             "doc_info")
    _backup(plan, a.out_psd)
    dw, dh = a.doc_size
    guards, estimated = eye_guard_boxes(dw, dh, a.eye_box)
    if estimated:
        warnings.append("Không có --eye-box: hộp mắt ƯỚC LƯỢNG cho chân dung chính diện — bắt buộc soi "
                        "ps_export_frame/get_selection_bounds và chỉnh lại trước khi lưu Final.")
    opacity = max(22, min(28, a.retouch_opacity))
    if opacity != a.retouch_opacity:
        warnings.append(f"retouch opacity {a.retouch_opacity}% ngoài dải 22–28% — đã kẹp về {opacity}%.")
    plan.add(_call("ps_recipe", "Nền retouch 1 history state; ảnh gốc giữ nguyên bên dưới.",
                   name="enhance_portrait",
                   args={"intensity": "low", "skin_smoothing": True, "use_neural_skin": False}),
             "skin_retouch_light")
    plan.ops("retouch_strength",
             _op("select_layer_by_name", name="Enhance Portrait"),
             _op("set_layer_opacity", opacity=opacity))
    _eye_guard_ops(plan, guards, "Enhance Portrait", a.feather if a.feather > 0 else 6)
    if a.chin_y is not None:
        # shirt_mask: cắt cứng mọi retouch dưới cằm (áo/cổ áo giữ nguyên texture vải)
        plan.ops("shirt_mask_note", _op("deselect"))
        warnings.append(f"--chin-y={a.chin_y}: sau eye guard, tô đen mask «Enhance Portrait» từ Y>={a.chin_y} "
                        "(ps_uxp batchplay hoặc thao tác tay) — IMT chưa có op trừ vùng mask riêng.")
    plan.ops("cleanup_selection", _op("deselect"))
    _srgb_and_save(plan, a.out_psd, a.preview_png)
    return {"eye_socket_guard": {"channel_name": "eye_socket_guard", "boxes": guards, "estimated": estimated,
                                 "masked_layer": "Enhance Portrait",
                                 "protects": ["nếp mí trên", "bọng mắt cười", "con ngươi đen", "chân mày"]},
            "retouch_opacity": opacity,
            "ui_steps": [{"id": "paint_fs_optional", "requires_user_consent": False,
                          "note": "Muốn chấm mụn: người dùng tô trên FS Low/High trong group, KHÔNG tô vào vùng eye guard."}]}


# --------------------------------------------------------------------------- build / validate
def build_payload(a: argparse.Namespace) -> dict:
    warnings: list[str] = []
    if a.sku_cutout:
        a.sku_cutout = _norm_path(a.sku_cutout)
        base = os.path.basename(a.sku_cutout)
        if not os.path.isfile(a.sku_cutout):
            warnings.append(f"Không thấy file SKU cutout trên đĩa: {a.sku_cutout}")
        if not re.fullmatch(r"SP_.+_CUTOUT\.png", base, flags=re.I):
            warnings.append(f"Tên '{base}' không theo chuẩn SP_*_CUTOUT.png — kiểm tra đúng SKU thật.")
    out_dir = os.path.dirname(_norm_path(a.out_json)) if a.out_json else _norm_path(os.getcwd())
    if not a.out_psd:
        a.out_psd = f"{out_dir}/{a.recipe.replace('-', '_')}_v7.psd"
    a.out_psd = _norm_path(a.out_psd)
    if not a.out_psd.lower().endswith(".psd"):
        a.out_psd += ".psd"
    a.preview_png = re.sub(r"\.psd$", "", a.out_psd, flags=re.I) + "_preview.png"

    plan = Plan()
    if a.recipe == "select-and-harmonize":
        extra = recipe_select_and_harmonize(a, plan, warnings)
    elif a.recipe == "commercial-poster-4layer":
        extra = recipe_commercial_poster(a, plan, warnings)
    else:
        extra = recipe_eye_safe_retouch(a, plan, warnings)
    calls = plan.done()
    payload = {
        "schema": SCHEMA,
        "recipe": a.recipe,
        "generated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "server": "Photoshop-MCP-IMT",
        "safety": {
            "never_close_user_document": True,
            "forbidden_operations": sorted(FORBIDDEN_OPS),
            "backup_before_edit": a.recipe != "commercial-poster-4layer",
            "color_profile": SRGB_PROFILE,
            "output_psd": a.out_psd,
            "output_preview_png": a.preview_png,
        },
        "calls": calls,
        **extra,
        "warnings": warnings,
    }
    validate_payload(payload)
    return payload


def _iter_ops(payload: dict):
    def walk(calls):
        for c in calls:
            t, args = c.get("tool"), c.get("args", {})
            if t == "ps_do":
                yield args.get("operation"), args.get("args", {})
            elif t == "ps_batch":
                for o in args.get("ops", []):
                    yield o["operation"], o["args"]
            elif t == "ps_recipe":
                yield "recipe:" + args.get("name", ""), args.get("args", {})
            else:
                yield t, args
    yield from walk(payload["calls"])
    yield from walk(payload.get("fallback_if_no_harmonize", []))


def validate_payload(p: dict) -> None:
    names = [n for n, _ in _iter_ops(p)]
    bad = FORBIDDEN_OPS.intersection(names)
    if bad:
        raise AssertionError(f"payload chứa operation cấm: {bad}")
    scripts = [c["args"].get("script", "") for c in p["calls"] if c["tool"] == "ps_execute_script"]
    if not any(SRGB_PROFILE in s for s in scripts):
        raise AssertionError("thiếu bước gắn sRGB IEC61966-2.1")
    saves = [c["args"] for c in p["calls"] if c["tool"] == "ps_save_document"]
    if not saves or saves[-1].get("format") != "PSD" or not saves[-1]["path"].lower().endswith(".psd"):
        raise AssertionError("bước lưu cuối phải là .PSD đa tầng")
    for c in p["calls"]:
        if c["tool"] == "ps_batch" and c["args"].get("stopOnError") is not True:
            raise AssertionError("ps_batch phải stopOnError=true")
    json.loads(json.dumps(p, ensure_ascii=False))


# --------------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="ps_mcp_recipe_generator",
        description="V7 — sinh payload JSON cho ps_batch / ps_recipe của Photoshop-MCP-IMT.")
    ap.add_argument("--recipe", choices=RECIPES, help="công thức cần sinh")
    ap.add_argument("--sku-cutout", help="ảnh PNG sản phẩm thật đã tách nền (chuẩn SP_*_CUTOUT.png)")
    ap.add_argument("--out-json", help="ghi payload ra file (mặc định in ra stdout)")
    ap.add_argument("--out-psd", help="đường dẫn .psd xuất ra (mặc định cạnh --out-json)")
    ap.add_argument("--self-test", action="store_true", help="tự kiểm thử, in SELF_TEST_OK nếu đạt")
    ap.add_argument("--doc-size", type=_parse_size, default=(3000, 4000), help="WxH tài liệu (eye-safe-retouch)")
    ap.add_argument("--eye-box", type=_parse_box, action="append", help="left,top,right,bottom của 1 mắt (lặp lại)")
    ap.add_argument("--chin-y", type=int, help="Y của cằm để nhắc shirt_mask (eye-safe-retouch)")
    ap.add_argument("--retouch-opacity", type=int, default=25, help="opacity group retouch, kẹp 22–28")
    ap.add_argument("--feather", type=int, default=2, help="feather px (remove_background 0–20 / eye guard)")
    ap.add_argument("--sku-x", type=int, default=0)
    ap.add_argument("--sku-y", type=int, default=0)
    ap.add_argument("--canvas", type=_parse_size, default=(1080, 1920), help="WxH poster (mặc định 1080x1920)")
    ap.add_argument("--doc-name", default="POSTER_V7")
    ap.add_argument("--bg-rgb", type=_parse_rgb, default=(246, 239, 228),
                    help="R,G,B nền tầng 01")
    ap.add_argument("--headline", default="TIÊU ĐỀ CHÍNH")
    ap.add_argument("--font-name", default="BeVietnamPro-ExtraBold", help="PostScript name")
    ap.add_argument("--font-size", type=int, default=64)
    return ap


def run(argv: list[str] | None = None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.recipe:
        ap.error("cần --recipe (hoặc --self-test)")
    if a.feather < 0 or a.feather > 20:
        ap.error("--feather phải trong 0..20")
    payload = build_payload(a)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if a.out_json:
        path = _norm_path(a.out_json)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
        print(f"[ps-v7] {a.recipe}: {len(payload['calls'])} calls -> {path}")
        for w in payload["warnings"]:
            print(f"[ps-v7][WARN] {w}")
    else:
        print(text)
    return 0


# --------------------------------------------------------------------------- self-test
def self_test() -> int:
    tmp = tempfile.mkdtemp(prefix="ps_v7_selftest_")
    try:
        sku = os.path.join(tmp, "SP_TEST_CUTOUT.png")
        with open(sku, "wb") as f:  # PNG 1x1 hợp lệ tối thiểu
            f.write(bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                                  "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"))
        ap = build_parser()
        checks = 0

        def gen(*argv: str) -> dict:
            nonlocal checks
            a = ap.parse_args(list(argv))
            p = build_payload(a)
            validate_payload(p)
            checks += 1
            return p

        # 1) select-and-harmonize có SKU
        p = gen("--recipe", "select-and-harmonize", "--sku-cutout", sku, "--out-json", os.path.join(tmp, "a.json"))
        ops = [n for n, _ in _iter_ops(p)]
        assert "recipe:remove_background" in ops and "place_image" in ops and "rasterize_layer" in ops
        place_args = [a_ for n, a_ in _iter_ops(p) if n == "place_image"][0]
        assert "filePath" in place_args
        assert p["ui_steps"][0]["requires_user_consent"] is True and p["harmonize_target_layer"] == "SKU_CUTOUT_REAL"
        assert not p["warnings"], p["warnings"]
        assert p["calls"][0]["tool"] == "ps_get_state"
        # 2) select-and-harmonize không SKU
        p = gen("--recipe", "select-and-harmonize", "--out-psd", os.path.join(tmp, "x"))
        assert p["harmonize_target_layer"] == "Subject" and p["safety"]["output_psd"].endswith(".psd")
        # 3) poster 4 tầng 9:16 + safe zone
        p = gen("--recipe", "commercial-poster-4layer", "--sku-cutout", sku, "--headline", "SÁNG DA 7 NGÀY",
                "--out-json", os.path.join(tmp, "b.json"))
        assert p["layers"] == ["01_BG_PLATE", "02_SKU_CUTOUT_REAL", "03_LIGHT_SHADOW", "04_HEADLINE"]
        hb = p["headline_box"]
        assert hb["safe_zone_9x16_ok"] and hb["x"] >= 54 and hb["x"] + hb["box_width"] <= 884 and hb["y"] >= 248
        renamed = [a_.get("name") for n, a_ in _iter_ops(p) if n in ("rename_layer", "create_layer")]
        assert all(l in renamed for l in p["layers"]), renamed
        texts = [a_ for n, a_ in _iter_ops(p) if n == "create_text_layer"]
        assert texts and texts[0]["text"] == "SÁNG DA 7 NGÀY"
        # 4) poster thiếu SKU -> cảnh báo
        p = gen("--recipe", "commercial-poster-4layer", "--canvas", "1920x1080")
        assert any("--sku-cutout" in w for w in p["warnings"])
        # 5) eye-safe-retouch với hộp mắt thật
        p = gen("--recipe", "eye-safe-retouch", "--doc-size", "3000x4000", "--eye-box", "900,1500,1350,1700",
                "--eye-box", "1650,1500,2100,1700", "--retouch-opacity", "40", "--chin-y", "2900")
        g = p["eye_socket_guard"]
        assert not g["estimated"] and len(g["boxes"]) == 2 and p["retouch_opacity"] == 28
        b0 = g["boxes"][0]
        assert b0["top"] < 1500 - 100 and b0["bottom"] > 1700 + 50 and b0["left"] < 900  # phủ chân mày + bọng mắt
        seq = [n for n, _ in _iter_ops(p)]
        i_save, i_inv, i_mask = seq.index("save_selection"), seq.index("invert_selection"), seq.index("create_layer_mask")
        assert seq.index("recipe:enhance_portrait") < i_save < i_inv < i_mask
        mask_args = [a_ for n, a_ in _iter_ops(p) if n == "create_layer_mask"][0]
        assert mask_args["layer_name"] == "Enhance Portrait"
        feather_args = [a_ for n, a_ in _iter_ops(p) if n == "feather_selection"][0]
        assert "pixels" in feather_args
        rect_args = [a_ for n, a_ in _iter_ops(p) if n == "select_rectangle"][0]
        assert rect_args["mode"] == "replace"
        assert any("22–28" in w for w in p["warnings"])
        # 6) eye-safe ước lượng
        p = gen("--recipe", "eye-safe-retouch")
        assert p["eye_socket_guard"]["estimated"] and any("ƯỚC LƯỢNG" in w for w in p["warnings"])
        # 7) op cấm bị chặn
        try:
            _op("close_document")
            raise SystemExit("FAIL: close_document không bị chặn")
        except ValueError:
            checks += 1
        # 8) safe zone: chạm cột nút phải nửa dưới -> False
        assert not safe_zone_ok(1080, 1920, 100, 1000, 900, 1200) and safe_zone_ok(1080, 1920, 100, 300, 1000, 700)
        checks += 1
        # 9) CLI ghi file UTF-8
        out = os.path.join(tmp, "cli.json")
        assert run(["--recipe", "eye-safe-retouch", "--out-json", out]) == 0
        with open(out, encoding="utf-8") as f:
            assert json.load(f)["schema"] == SCHEMA
        checks += 1
        # 10) tham số sai
        for bad in (["--recipe", "nope"], ["--eye-box", "1,2,3"], ["--canvas", "abc"], ["--bg-rgb", "300,0,0"]):
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    ap.parse_args(bad)
                raise SystemExit(f"FAIL: chấp nhận tham số sai {bad}")
            except SystemExit as e:
                if e.code == 0 or (isinstance(e.code, str) and e.code.startswith("FAIL")):
                    raise
            checks += 1
        print(f"[ps-v7] {checks} checks passed")
        print("SELF_TEST_OK")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(run())
