#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTPM K6/K4 SKU & Delivery Guard (V7).

Công cụ kiểm soát 3 lỗi chết người của dự án Hằng Thu Pharma:
  1. Dùng sai/thiếu ảnh sản phẩm thật SP_*_CUTOUT.png (hộp trắng AI giả, nhầm SKU).
  2. Đặt sai tên file Final (phải là "<YYMMDD> HTPM <tên tiếng Việt có dấu> final.mp4").
  3. Tạo thư mục con thừa cho từng bài lẻ trong thư mục ngày (chỉ cho phép "Ngang\\").

Ví dụ:
  python -X utf8 htpm_sku_and_delivery_guard.py --match-sku "Combo Điều Kinh HT và Gel Phụ Khang"
  python -X utf8 htpm_sku_and_delivery_guard.py --format-name --date 261128 --title "5 sản phẩm tuổi 25" --orientation 16:9
  python -X utf8 htpm_sku_and_delivery_guard.py --check-name "261128 HTPM Ngọc Long Hoàn final.mp4"
  python -X utf8 htpm_sku_and_delivery_guard.py --audit-folder "Z:\\...\\K6 - Hằng Thu Pharma"
  python -X utf8 htpm_sku_and_delivery_guard.py --self-test

Mã thoát: 0 = OK · 1 = có lỗi (ERROR) · 2 = không khớp SKU / tham số sai.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import tempfile
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Cấu hình chuẩn
# ---------------------------------------------------------------------------
DEFAULT_CUTOUT_DIR = Path(r"C:\AI\full studio\output\batch-htav-261125\product_cutouts")
CUTOUT_DIR_FALLBACKS = [
    DEFAULT_CUTOUT_DIR,
    Path(r"D:\AI\full studio\output\batch-htav-261125\product_cutouts"),
]
_SHORTCUT_HTPM = r".shortcut-targets-by-id\1qjnlz_54ZT5OlI9dKMelZ5PJauD4etj-\hằng thu pharma\05. Video Hoàn Thiện"
_MYCOMP_HTPM = r"Máy tính khác\My Computer\hằng thu pharma\05. Video Hoàn Thiện"
CHANNEL_CANDIDATES = {
    "K6": [
        Path(rf"Z:\{_SHORTCUT_HTPM}\K6 - Hằng Thu Pharma"),
        Path(rf"G:\{_SHORTCUT_HTPM}\K6 - Hằng Thu Pharma"),
        Path(rf"Z:\{_MYCOMP_HTPM}\K6 - Hằng Thu Pharma"),
    ],
    "K4": [
        Path(rf"G:\{_SHORTCUT_HTPM}\K4 - Mẹ Chồng Nàng Dâu"),
        Path(rf"Z:\{_SHORTCUT_HTPM}\K4 - Mẹ Chồng Nàng Dâu"),
        Path(rf"Z:\{_MYCOMP_HTPM}\K4 - Mẹ Chồng Nàng Dâu"),
        Path(rf"Z:\{_MYCOMP_HTPM}\K4 - Hằng Thu Pharma"),
    ],
}
CHANNEL_ROOTS = {
    k: next((p for p in cands if p.is_dir()), cands[0])
    for k, cands in CHANNEL_CANDIDATES.items()
}
BACKUP_ROOTS = [
    Path(r"D:\XUẤT CAPCUT\hằng thu pharma"),
    Path(r"Z:\Drive của tôi\AI_Full_Studio\04_Videos_Final"),
    Path(r"G:\Drive của tôi\AI_Full_Studio\04_Videos_Final"),
]
HORIZONTAL_SUBDIR = "Ngang"
VIDEO_EXTS = {".mp4", ".mov", ".m4v"}
DAY_FOLDER_RE = re.compile(r"^(\d{6}) - Ngày (\d{2})\.(\d{2})\.(\d{4})$")
FINAL_NAME_RE = re.compile(r"^(\d{6}) HTPM (.+) final\.mp4$")
FORBIDDEN_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# Token được phép viết hoa trong tiêu đề (không tính là "đặt tên in hoa")
ALLOWED_UPPER_TOKENS = {"HT", "HTPM", "LT", "VIP", "K6", "K4", "TVC", "CT", "SP", "USP", "QC", "KOL", "AI"}
COMBO_HINT_RE = re.compile(r"\b(combo|lieu\s*trinh|bo\s*doi|bo\s*ba|set\s*qua|tron\s*bo|cap\s*doi)\b")


# ---------------------------------------------------------------------------
# Chuẩn hóa tiếng Việt
# ---------------------------------------------------------------------------
def strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return text.replace("đ", "d").replace("Đ", "D")


def norm(text: str) -> str:
    """Bỏ dấu + chữ thường + gom khoảng trắng (giữ ký tự '+')."""
    t = strip_accents(text).lower()
    t = re.sub(r"[.,;:!?\n\r()\[\]]+", " | ", t)  # ranh giới mệnh đề
    t = re.sub(r"[^a-z0-9+|]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def raw_lower(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text).lower())


def has_vietnamese_diacritics(text: str) -> bool:
    return strip_accents(text) != text


# ---------------------------------------------------------------------------
# Bảng khóa cứng SKU -> SP_*_CUTOUT.png
# ---------------------------------------------------------------------------
@dataclass
class Sku:
    key: str
    name: str
    primary: str
    patterns: list  # list[(regex, "norm"|"raw")]
    alternates: list = field(default_factory=list)
    combo: str | None = None
    exclude_if: list = field(default_factory=list)  # regex trên norm: nếu khớp thì bỏ SKU này


SKUS: list[Sku] = [
    Sku("NGOC_LONG_HOAN", "Ngọc Long Hoàn", "SP_NGOC_LONG_HOAN_CUTOUT.png",
        [(r"\bngoc\s*long\s*hoan\b", "norm"), (r"\bngoc\s*long\b", "norm"), (r"\bnlh\b", "norm")]),
    Sku("VIEN_DAT_HOP_XANH", "Viên Đặt Phụ Khoa Hộp Xanh", "SP_VIEN_DAT_HOP_XANH_CUTOUT.png",
        [(r"\bhop\s*xanh\b", "norm"), (r"\bphu\s*khoa\s*hop\s*xanh\b", "norm"),
         (r"\bvien\s*dat\s*(?:phu\s*khoa\s*)?(?!lt\s*(?:plus|\+))(?:\bhang\s*thu\b|\bhop\s*xanh\b|$)", "norm"),
         (r"\bvien\s*dat\b(?!\s*(?:phu\s*khoa\s*)?lt\s*(?:plus|\+))", "norm")],
        alternates=["SP_HOP_XANH_CUTOUT.png"]),
    Sku("ROMANCE_VIP", "Viên Dưỡng / DDVS Romance VIP", "SP_ROMANCE_VIP_CUTOUT.png",
        [(r"\bromance\s*vip\b", "norm"), (r"\bvip\s*romance\b", "norm"),
         (r"\b(?:ddvs|dung\s*dich\s*ve\s*sinh)\s*romance\b", "norm")]),
    Sku("ROMANCE_LOVE", "Viên Dưỡng Romance Love", "SP_ROMANCE_LOVE_CUTOUT.png",
        [(r"\bromance\s*love\b", "norm"), (r"\bvien\s*duong\s*romance\b(?!\s*vip)", "norm"),
         (r"(?<!ddvs )(?<!dung dich ve sinh )\bromance\b(?!\s*vip)", "norm")]),
    Sku("GEL_PHU_KHANG", "Gel Phụ Khang Hằng Thu", "SP_GEL_PHU_KHANG_CUTOUT.png",
        [(r"\bgel\s*phu\s*khang\b", "norm"), (r"\bphu\s*khang\b", "norm")],
        combo="SP_GEL_PHU_KHANG_COMBO_CUTOUT.png"),
    Sku("DIEU_KINH_HT", "Điều Kinh HT", "SP_DIEU_KINH_HT_CUTOUT.png",
        [(r"\bdieu\s*kinh\s*(bo\s*trung\s*)?(ht|hang\s*thu)?\b", "norm")],
        alternates=["SP_DIEU_KINH_CUTOUT.png"], combo="SP_DIEU_KINH_COMBO_CUTOUT.png"),
    Sku("DA_DAY_HT", "Dạ Dày HT", "SP_DA_DAY_HT_BOX_CUTOUT.png",
        [(r"dạ\s*dày", "raw"), (r"\bda\s*day\s*(ht|hang\s*thu)\b", "norm"), (r"\bdaday\b", "norm")],
        alternates=["SP_DA_DAY_HT_PILLS_CUTOUT.png"], combo="SP_DA_DAY_HT_COMBO_CUTOUT.png"),
    Sku("LT_PLUS", "LT Plus", "SP_LT_PLUS_CUTOUT.png",
        [(r"\blt\s*(plus|\+)", "norm"), (r"\bltplus\b", "norm")],
        combo="SP_LT_PLUS_COMBO_CUTOUT.png"),
    Sku("WHITESKIN", "Legend WhiteSkin (combo)", "SP_WHITESKIN_COMBO_CUTOUT.png",
        [(r"\bwhite\s*skin\b", "norm"), (r"\bwhiteskin\b", "norm")], combo="SP_WHITESKIN_COMBO_CUTOUT.png"),
]
SKU_BY_KEY = {s.key: s for s in SKUS}


def resolve_cutout_dir(override: str | None) -> Path:
    if override:
        return Path(override)
    for cand in CUTOUT_DIR_FALLBACKS:
        if cand.is_dir():
            return cand
    return DEFAULT_CUTOUT_DIR


def match_sku(text: str, cutout_dir: Path | None = None) -> list[dict]:
    """Trả về danh sách SKU xuất hiện trong kịch bản, theo thứ tự xuất hiện."""
    cutout_dir = cutout_dir or resolve_cutout_dir(None)
    n_text, r_text = norm(text), raw_lower(text)
    hits = []
    for sku in SKUS:
        if any(re.search(rx, n_text) for rx in sku.exclude_if):
            continue
        best = None
        for rx, mode in sku.patterns:
            hay = n_text if mode == "norm" else r_text
            m = re.search(rx, hay)
            if m:
                # quy vị trí raw về vị trí xấp xỉ trên norm để sắp thứ tự
                pos = m.start() if mode == "norm" else len(norm(r_text[: m.start()]))
                if best is None or pos < best[0]:
                    best = (pos, m.group(0))
        if best is not None:
            hits.append((best[0], best[1], sku))
    hits.sort(key=lambda h: h[0])
    results = []
    for i, (pos, hit, sku) in enumerate(hits):
        # Cửa sổ combo: trong cùng mệnh đề, không vượt qua SKU lân cận
        lo = max(0, pos - 40, hits[i - 1][0] + len(hits[i - 1][1]) if i else 0)
        hi = min(len(n_text), pos + len(hit) + 25, hits[i + 1][0] if i + 1 < len(hits) else len(n_text))
        left, right = n_text[lo:pos], n_text[pos:hi]
        window = left.rsplit("|", 1)[-1] + right.split("|", 1)[0]
        want_combo = bool(sku.combo) and bool(COMBO_HINT_RE.search(window))
        chosen = sku.combo if want_combo else sku.primary
        files = [chosen] + [f for f in [sku.primary, *sku.alternates, sku.combo] if f and f != chosen]
        results.append({
            "key": sku.key,
            "name": sku.name,
            "matched_text": hit,
            "position": pos,
            "combo": want_combo,
            "cutout": str(cutout_dir / chosen),
            "cutout_exists": (cutout_dir / chosen).is_file(),
            "alternates": [str(cutout_dir / f) for f in dict.fromkeys(files[1:])],
        })
    # Romance VIP thắng Romance Love khi chỉ có cụm "romance vip"
    keys = {r["key"] for r in results}
    if "ROMANCE_VIP" in keys and "ROMANCE_LOVE" in keys and not re.search(r"\bromance\s*love\b", n_text):
        if not re.search(r"\bromance\b(?!\s*vip)", n_text):
            results = [r for r in results if r["key"] != "ROMANCE_LOVE"]
    results.sort(key=lambda r: r["position"])
    return results


# ---------------------------------------------------------------------------
# Đặt tên & đường dẫn giao hàng
# ---------------------------------------------------------------------------
def parse_yymmdd(s: str) -> _dt.date:
    if not re.fullmatch(r"\d{6}", s or ""):
        raise ValueError(f"Ngày '{s}' phải đúng 6 chữ số YYMMDD (vd 261128)")
    return _dt.date(2000 + int(s[:2]), int(s[2:4]), int(s[4:6]))


def day_folder_name(yymmdd: str) -> str:
    d = parse_yymmdd(yymmdd)
    return f"{yymmdd} - Ngày {d.day:02d}.{d.month:02d}.{d.year:04d}"


def _upper_ratio_issue(title: str) -> bool:
    words = [w for w in re.findall(r"[^\W\d_]+", title) if w.upper() not in ALLOWED_UPPER_TOKENS]
    letters = "".join(words)
    if len(letters) < 4:
        return False
    return sum(ch.isupper() for ch in letters) / len(letters) > 0.6


def clean_title(title: str) -> tuple[str, list[str]]:
    warns = []
    t = unicodedata.normalize("NFC", title or "").strip()
    if "_" in t:
        warns.append("Đã thay '_' bằng khoảng trắng (cấm tên gạch dưới).")
        t = t.replace("_", " ")
    if FORBIDDEN_CHARS_RE.search(t):
        warns.append("Đã loại ký tự cấm trong tên file Windows.")
        t = FORBIDDEN_CHARS_RE.sub(" ", t)
    t = re.sub(r"\.(mp4|mov)$", "", t, flags=re.I)
    t = re.sub(r"^\d{6}\s+", "", t)
    t = re.sub(r"^htpm\s+", "", t, flags=re.I)
    t = re.sub(r"(\s+final)+$", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" .-")
    if not t:
        raise ValueError("Tiêu đề rỗng sau khi làm sạch.")
    if not has_vietnamese_diacritics(t):
        warns.append("Tiêu đề không có dấu tiếng Việt — nên viết tiếng Việt có dấu.")
    if _upper_ratio_issue(t):
        warns.append("Tiêu đề đang IN HOA — chuẩn là chữ thường có dấu (giữ HT/LT/VIP).")
    return t, warns


def format_name(yymmdd: str, title: str, channel: str = "K6", orientation: str = "9:16",
                root: str | None = None) -> dict:
    parse_yymmdd(yymmdd)
    t, warns = clean_title(title)
    name = f"{yymmdd} HTPM {t} final.mp4"
    base = Path(root) if root else CHANNEL_ROOTS[channel]
    folder = base / day_folder_name(yymmdd)
    if orientation == "16:9":
        folder = folder / HORIZONTAL_SUBDIR
    return {"file_name": name, "day_folder": day_folder_name(yymmdd), "target_dir": str(folder),
            "target_path": str(folder / name), "orientation": orientation, "channel": channel,
            "backups": [str(b / name) for b in BACKUP_ROOTS], "warnings": warns}


def check_final_name(file_name: str, expected_date: str | None = None) -> dict:
    errors, warns = [], []
    nfc = unicodedata.normalize("NFC", file_name)
    m = FINAL_NAME_RE.match(nfc)
    if not m:
        errors.append("Sai công thức '<YYMMDD> HTPM <tên tiếng Việt có dấu> final.mp4'.")
        if "_" in nfc:
            errors.append("Tên chứa '_' (cấm kiểu HTPM_TEN_FINAL.mp4).")
        return {"file": file_name, "ok": False, "errors": errors, "warnings": warns}
    date_s, title = m.group(1), m.group(2)
    try:
        parse_yymmdd(date_s)
    except ValueError as e:
        errors.append(f"Ngày không hợp lệ: {e}")
    if expected_date and date_s != expected_date:
        warns.append(f"Ngày trong tên ({date_s}) khác ngày thư mục ({expected_date}).")
    if "_" in title:
        errors.append("Tiêu đề chứa '_' (cấm).")
    if "  " in title or title != title.strip():
        errors.append("Tiêu đề có khoảng trắng thừa.")
    if _upper_ratio_issue(title):
        errors.append("Tiêu đề IN HOA (cấm) — dùng chữ thường có dấu.")
    if not has_vietnamese_diacritics(title):
        warns.append("Tiêu đề không dấu — nên dùng tiếng Việt có dấu.")
    if re.search(r"\bfinal\b", title, re.I):
        errors.append("Lặp chữ 'final' trong tiêu đề.")
    return {"file": file_name, "ok": not errors, "errors": errors, "warnings": warns}


# ---------------------------------------------------------------------------
# Kiểm tra thư mục giao hàng
# ---------------------------------------------------------------------------
def _audit_day_folder(day: Path, report: dict) -> None:
    m = DAY_FOLDER_RE.match(unicodedata.normalize("NFC", day.name))
    date_s = None
    if m:
        date_s = m.group(1)
        try:
            if day_folder_name(date_s) != unicodedata.normalize("NFC", day.name):
                report["errors"].append(f"[{day.name}] Tên thư mục ngày lệch: chuẩn là '{day_folder_name(date_s)}'.")
        except ValueError as e:
            report["errors"].append(f"[{day.name}] Ngày không hợp lệ: {e}")
    for entry in sorted(day.iterdir(), key=lambda p: p.name):
        if entry.is_dir():
            if entry.name == HORIZONTAL_SUBDIR:
                for sub in sorted(entry.iterdir(), key=lambda p: p.name):
                    if sub.is_dir():
                        report["errors"].append(f"[{day.name}\\Ngang] CẤM thư mục con thừa: '{sub.name}'.")
                    else:
                        _audit_file(sub, date_s, report, horizontal=True)
            else:
                report["errors"].append(
                    f"[{day.name}] CẤM thư mục con cho bài lẻ: '{entry.name}' — chuyển file ra phẳng thư mục ngày "
                    f"(chỉ được phép '{HORIZONTAL_SUBDIR}\\').")
                report["extra_subfolders"].append(str(entry))
                for f in entry.rglob("*"):
                    if f.is_file() and f.suffix.lower() in VIDEO_EXTS:
                        _audit_file(f, date_s, report)
        else:
            _audit_file(entry, date_s, report)


def _audit_file(f: Path, date_s: str | None, report: dict, horizontal: bool = False) -> None:
    if f.suffix.lower() not in VIDEO_EXTS:
        return
    report["videos_checked"] += 1
    res = check_final_name(f.name, date_s)
    for e in res["errors"]:
        report["errors"].append(f"[{f.parent.name}] '{f.name}': {e}")
    for w in res["warnings"]:
        report["warnings"].append(f"[{f.parent.name}] '{f.name}': {w}")


def audit_folder(path: str | Path) -> dict:
    p = Path(path)
    report = {"path": str(p), "ok": False, "videos_checked": 0, "day_folders": 0,
              "errors": [], "warnings": [], "extra_subfolders": []}
    if not p.is_dir():
        report["errors"].append(f"Không tìm thấy thư mục: {p}")
        return report
    pname = unicodedata.normalize("NFC", p.name)
    if DAY_FOLDER_RE.match(pname):
        report["day_folders"] = 1
        _audit_day_folder(p, report)
    elif pname == HORIZONTAL_SUBDIR and DAY_FOLDER_RE.match(unicodedata.normalize("NFC", p.parent.name)):
        report["day_folders"] = 1
        _audit_day_folder(p.parent, report)
    else:  # thư mục kênh (K6/K4 root)
        for entry in sorted(p.iterdir(), key=lambda q: q.name):
            if entry.is_dir():
                if DAY_FOLDER_RE.match(unicodedata.normalize("NFC", entry.name)):
                    report["day_folders"] += 1
                    _audit_day_folder(entry, report)
                else:
                    report["warnings"].append(
                        f"Thư mục '{entry.name}' ở gốc kênh không theo chuẩn '<YYMMDD> - Ngày DD.MM.YYYY'.")
            elif entry.suffix.lower() in VIDEO_EXTS:
                report["errors"].append(f"Video '{entry.name}' nằm ở gốc kênh — phải vào thư mục ngày.")
    report["ok"] = not report["errors"]
    return report


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
def self_test() -> bool:
    fails = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)

    cdir = resolve_cutout_dir(None)
    keys = lambda txt: [r["key"] for r in match_sku(txt, cdir)]

    check(keys("Chị em dùng Ngọc Long Hoàn mỗi sáng") == ["NGOC_LONG_HOAN"], "match NLH")
    check(keys("Viên đặt phụ khoa hộp xanh của Hằng Thu") == ["VIEN_DAT_HOP_XANH"], "match hộp xanh")
    check(keys("Viên đặt phụ khoa LT Plus 3 tín hiệu báo động") == ["LT_PLUS"], "LT Plus không nhầm sang Hộp Xanh")
    check(keys("Viên đặt phụ khoa LT Plus và Viên đặt phụ khoa hộp xanh")
          == ["LT_PLUS", "VIEN_DAT_HOP_XANH"], "match cả LT Plus lẫn Hộp Xanh")
    check(keys("Viên dưỡng Romance VIP cao cấp") == ["ROMANCE_VIP"], "match VIP")
    check(keys("Dung dịch vệ sinh Romance VIP làm sạch chuẩn pH") == ["ROMANCE_VIP"], "match DDVS Romance VIP")
    check(keys("viên dưỡng romance love") == ["ROMANCE_LOVE"], "match Love")
    check(keys("Viên dưỡng Romance cho chị em") == ["ROMANCE_LOVE"], "match Romance mặc định Love")
    check(set(keys("So sánh Romance Love và Romance VIP")) == {"ROMANCE_LOVE", "ROMANCE_VIP"}, "match Love+VIP")
    check(keys("Gel Phụ Khang Hằng Thu làm sạch dịu nhẹ") == ["GEL_PHU_KHANG"], "match gel")
    check(keys("Điều Kinh Bổ Trứng HT giúp kinh nguyệt đều") == ["DIEU_KINH_HT"], "match điều kinh")
    check(keys("Đau dạ dày, trào ngược thì dùng Dạ Dày HT") == ["DA_DAY_HT"], "match dạ dày")
    check(keys("Da dày sừng, lỗ chân lông to") == [], "không nhầm 'da dày' (da) thành Dạ Dày HT")
    check(keys("LT Plus bổ gan") == ["LT_PLUS"], "match LT Plus")
    check(keys("lt+ cho người hay thức khuya") == ["LT_PLUS"], "match lt+")
    check(keys("Legend WhiteSkin chống oxy hóa") == ["WHITESKIN"], "match WhiteSkin")
    check(keys("Video về chăm sóc da mặt") == [], "không khớp SKU")
    check(keys("Đầu tiên LT Plus, sau đó Ngọc Long Hoàn, cuối cùng Gel Phụ Khang")
          == ["LT_PLUS", "NGOC_LONG_HOAN", "GEL_PHU_KHANG"], "thứ tự xuất hiện")
    combo = match_sku("Combo Điều Kinh HT liệu trình 3 tháng, sau đó dùng thêm Gel Phụ Khang", cdir)
    check(len(combo) == 2 and combo[0]["combo"] and not combo[1]["combo"]
          and combo[0]["cutout"].endswith("SP_DIEU_KINH_COMBO_CUTOUT.png")
          and combo[1]["cutout"].endswith("SP_GEL_PHU_KHANG_CUTOUT.png"),
          "combo tách theo mệnh đề")
    single = match_sku("Điều Kinh HT", cdir)
    check(single and single[0]["cutout"].endswith("SP_DIEU_KINH_HT_CUTOUT.png"), "đơn điều kinh")

    # Mọi file trong bảng khóa phải tồn tại khi thư mục cutout có mặt
    if cdir.is_dir():
        for s in SKUS:
            for f in [s.primary, *s.alternates, s.combo]:
                if f:
                    check((cdir / f).is_file(), f"thiếu cutout {f}")

    # Đặt tên
    r = format_name("261128", "5 sản phẩm tuổi 25")
    check(r["file_name"] == "261128 HTPM 5 sản phẩm tuổi 25 final.mp4", "format_name cơ bản")
    check(r["day_folder"] == "261128 - Ngày 28.11.2026", "day folder")
    check(not r["target_dir"].endswith("Ngang"), "9:16 không vào Ngang")
    r2 = format_name("261128", "HTPM_Ngọc_Long_Hoàn final.mp4", orientation="16:9")
    check(r2["file_name"] == "261128 HTPM Ngọc Long Hoàn final.mp4", f"format_name làm sạch: {r2['file_name']}")
    check(r2["target_dir"].endswith(os.sep + "Ngang"), "16:9 vào Ngang")
    r_k4 = format_name("261128", "Mẹ chồng nàng dâu tập 1", channel="K4", orientation="16:9")
    check(r_k4["target_dir"].endswith(os.sep + "Ngang"), "K4 16:9 vào Ngang")
    try:
        format_name("261332", "x")
        check(False, "ngày sai phải lỗi")
    except ValueError:
        pass
    check(check_final_name("261128 HTPM Ngọc Long Hoàn final.mp4")["ok"], "tên chuẩn OK")
    check(not check_final_name("HTPM_5_SAN_PHAM_FINAL.mp4")["ok"], "tên gạch dưới bị bắt")
    check(not check_final_name("261127 ệ thống 84 Agent AI final.mp4")["ok"], "tên thiếu HTPM bị bắt")
    check(not check_final_name("261128 HTPM NGỌC LONG HOÀN final.mp4")["ok"], "tên IN HOA bị bắt")
    check(check_final_name("261128 HTPM LT Plus và Romance VIP final.mp4")["ok"], "token HT/LT/VIP được phép")
    check(not check_final_name("261128 HTPM Ngọc Long Hoàn.mp4")["ok"], "thiếu final bị bắt")

    # Audit thư mục giả lập
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "K6 - Hằng Thu Pharma"
        good = root / "261128 - Ngày 28.11.2026"
        (good / "Ngang").mkdir(parents=True)
        (good / "261128 HTPM Ngọc Long Hoàn final.mp4").write_bytes(b"")
        (good / "261128 HTPM Ngọc Long Hoàn final.mp4.qc_pass.json").write_text("{}", encoding="utf-8")
        (good / "261128 HTPM 01 Ngọc Long Hoàn final.jpg").write_bytes(b"")
        (good / "Ngang" / "261128 HTPM Ngọc Long Hoàn final.mp4").write_bytes(b"")
        rep = audit_folder(good)
        check(rep["ok"] and rep["videos_checked"] == 2, f"audit thư mục đúng chuẩn: {rep['errors']}")
        bad = root / "261127 - Ngày 27.11.2026"
        (bad / "261127 - Video Gel Phụ Khang").mkdir(parents=True)
        (bad / "261127 - Video Gel Phụ Khang" / "HTPM_GEL_FINAL.mp4").write_bytes(b"")
        (bad / "261127 HTPM gel phụ khang final.mp4").write_bytes(b"")
        rep2 = audit_folder(bad)
        check(not rep2["ok"] and len(rep2["extra_subfolders"]) == 1, "audit bắt thư mục con thừa")
        check(any("HTPM_GEL_FINAL" in e for e in rep2["errors"]), "audit bắt tên sai trong thư mục con")
        rep3 = audit_folder(root)
        check(rep3["day_folders"] == 2 and not rep3["ok"], "audit gốc kênh")

    if fails:
        print("SELF_TEST_FAIL")
        for f in fails:
            print("  ✗", f)
        return False
    print(f"Cutout dir: {cdir} ({'có' if cdir.is_dir() else 'KHÔNG có'})")
    print("SELF_TEST_OK")
    return True


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _emit(obj, as_json: bool, text_fn) -> None:
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        text_fn(obj)


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="HTPM K6/K4 SKU & Delivery Guard V7")
    ap.add_argument("--match-sku", metavar="TEXT", help="Tên sản phẩm / kịch bản để ánh xạ SP_*_CUTOUT.png")
    ap.add_argument("--script-file", help="Đọc kịch bản từ file .txt/.md để ánh xạ SKU")
    ap.add_argument("--cutout-dir", help=f"Thư mục cutout (mặc định {DEFAULT_CUTOUT_DIR})")
    ap.add_argument("--format-name", action="store_true", help="Sinh tên & đường dẫn Final chuẩn")
    ap.add_argument("--date", help="YYMMDD (mặc định hôm nay)")
    ap.add_argument("--title", help="Tên nội dung tiếng Việt có dấu")
    ap.add_argument("--channel", choices=sorted(CHANNEL_ROOTS), default="K6")
    ap.add_argument("--orientation", choices=["9:16", "16:9"], default="9:16")
    ap.add_argument("--root", help="Ghi đè thư mục gốc kênh")
    ap.add_argument("--check-name", metavar="FILE", help="Kiểm tra 1 tên file Final")
    ap.add_argument("--audit-folder", metavar="PATH", help="Kiểm tra thư mục kênh / thư mục ngày")
    ap.add_argument("--json", action="store_true", help="Xuất JSON")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)

    if a.self_test:
        return 0 if self_test() else 1

    rc, did = 0, False
    if a.match_sku or a.script_file:
        did = True
        text = a.match_sku or ""
        if a.script_file:
            text += "\n" + Path(a.script_file).read_text(encoding="utf-8")
        res = match_sku(text, resolve_cutout_dir(a.cutout_dir))

        def _t(rs):
            if not rs:
                print("✗ KHÔNG khớp SKU Hằng Thu Pharma nào — CẤM dùng hộp trắng/hộp AI giả. Xác nhận lại tên sản phẩm.")
                return
            for r in rs:
                flag = "✓" if r["cutout_exists"] else "✗ THIẾU FILE"
                print(f"{flag} {r['name']} [{r['key']}]{' (combo)' if r['combo'] else ''} ← '{r['matched_text']}'")
                print(f"    {r['cutout']}")
                for alt in r["alternates"]:
                    print(f"    alt: {alt}")
        _emit(res, a.json, _t)
        if not res:
            rc = 2
        elif not all(r["cutout_exists"] for r in res):
            rc = 1

    if a.format_name:
        did = True
        if not a.title:
            ap.error("--format-name cần --title")
        date_s = a.date or _dt.date.today().strftime("%y%m%d")
        try:
            r = format_name(date_s, a.title, a.channel, a.orientation, a.root)
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr)
            return 2

        def _t(r):
            print(r["file_name"])
            print(f"→ {r['target_path']}")
            for b in r["backups"]:
                print(f"  sao lưu: {b}")
            for w in r["warnings"]:
                print(f"  ⚠ {w}")
        _emit(r, a.json, _t)

    if a.check_name:
        did = True
        r = check_final_name(a.check_name)

        def _t(r):
            print(("✓ OK " if r["ok"] else "✗ LỖI ") + r["file"])
            for e in r["errors"]:
                print(f"  ✗ {e}")
            for w in r["warnings"]:
                print(f"  ⚠ {w}")
        _emit(r, a.json, _t)
        rc = rc or (0 if r["ok"] else 1)

    if a.audit_folder:
        did = True
        r = audit_folder(a.audit_folder)

        def _t(r):
            print(f"{'✓ ĐẠT' if r['ok'] else '✗ KHÔNG ĐẠT'} — {r['path']}")
            print(f"  thư mục ngày: {r['day_folders']} · video đã kiểm: {r['videos_checked']}")
            for e in r["errors"]:
                print(f"  ✗ {e}")
            for w in r["warnings"]:
                print(f"  ⚠ {w}")
        _emit(r, a.json, _t)
        rc = rc or (0 if r["ok"] else 1)

    if not did:
        ap.print_help()
        return 2
    return rc


if __name__ == "__main__":
    sys.exit(main())
