#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Studio KPI Financial & Production Sheet Generator (V7 Ultimate)
===============================================================
Xuất bảng tính đa sheet chuẩn tiếng Việt dành cho Agency / AI Full Studio:
  1. `Tong_Quan_KPI`       - Dashboard điều hành liên kết động 100% từ 3 sheet chi tiết
  2. `Ngan_Sach_Ads_ROAS`  - Kế hoạch Ngân sách Ads, Chi phí thực tế, Doanh thu, ROAS, CPA, Biên LN
  3. `Ton_Kho_SKU`         - Quản lý Tồn kho SKU, Số ngày đủ bán (DOS), Cảnh báo & Đề xuất nhập
  4. `Lich_San_Xuat_Video` - Lịch sản xuất Video chuẩn YYMMDD, Trạng thái QC PASS & Đơn giá/giây

Đặc tính chuẩn V7:
  - Dùng `openpyxl` xuất `.xlsx` chuẩn định dạng tiền tệ VNĐ (`#,##0" ₫"`), đóng băng dòng tiêu đề,
    màu sắc phân tầng tài chính rõ ràng, biểu đồ cột so sánh Doanh thu vs Chi phí theo kênh.
  - Fallback tự động sang SpreadsheetML 2003 XML hợp lệ (`<?mso-application progid="Excel.Sheet"?>`)
    kèm bộ chuyển đổi công thức A1 -> R1C1 chuẩn xác khi môi trường thiếu `openpyxl`.
  - 100% ô tính toán sử dụng công thức Excel động (`=SUM(...)`, `=IFERROR(...)`, `=COUNTIF(...)`,
    `=SUMIF(...)`, `=COUNTA(...)`, `=AVERAGE(...)`, `=ROUNDUP(...)`).

Ví dụ CLI:
  python -X utf8 studio_kpi_financial_sheet.py --self-test
  python -X utf8 studio_kpi_financial_sheet.py --input-json data.json --out-xlsx report.xlsx
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    import openpyxl
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


# =============================================================================
# 1. MẪU DỮ LIỆU CHUẨN STUDIO (Dùng khi --self-test hoặc chạy không truyền JSON)
# =============================================================================

DEFAULT_STUDIO_DATA: Dict[str, Any] = {
    "brand": "Hằng Thu Pharma (HTPM)",
    "period": "Tháng 11/2026",
    "prepared_by": "AI Full Studio — Phòng Vận Hành & Media",
    "ads_campaigns": [
        {
            "code": "ADS-01",
            "channel": "TikTok Ads",
            "campaign": "Reels Chuyển Đổi - 5 Sản Phẩm Tuổi 25",
            "planned_budget_vnd": 45_000_000,
            "actual_spend_vnd": 42_500_000,
            "orders": 365,
            "revenue_vnd": 211_700_000,
            "cogs_ops_vnd": 74_095_000,
        },
        {
            "code": "ADS-02",
            "channel": "TikTok Ads",
            "campaign": "Series Chị Hằng Tư Vấn Ngồi Bàn (K6)",
            "planned_budget_vnd": 35_000_000,
            "actual_spend_vnd": 33_800_000,
            "orders": 248,
            "revenue_vnd": 146_320_000,
            "cogs_ops_vnd": 51_212_000,
        },
        {
            "code": "ADS-03",
            "channel": "Facebook Reels Ads",
            "campaign": "TVC Thương Hiệu Phụ Khoa Cao Cấp",
            "planned_budget_vnd": 50_000_000,
            "actual_spend_vnd": 48_200_000,
            "orders": 295,
            "revenue_vnd": 179_950_000,
            "cogs_ops_vnd": 62_982_500,
        },
        {
            "code": "ADS-04",
            "channel": "Facebook Reels Ads",
            "campaign": "Retargeting Khách Xem Video > 75%",
            "planned_budget_vnd": 20_000_000,
            "actual_spend_vnd": 18_600_000,
            "orders": 172,
            "revenue_vnd": 108_360_000,
            "cogs_ops_vnd": 37_926_000,
        },
        {
            "code": "ADS-05",
            "channel": "YouTube Ads",
            "campaign": "YouTube Shorts & TVC 16:9 Nhận Diện",
            "planned_budget_vnd": 25_000_000,
            "actual_spend_vnd": 21_400_000,
            "orders": 88,
            "revenue_vnd": 51_040_000,
            "cogs_ops_vnd": 17_864_000,
        },
        {
            "code": "ADS-06",
            "channel": "Shopee Ads",
            "campaign": "Đấu Thầu Từ Khóa & Gian Hàng Chính Hãng",
            "planned_budget_vnd": 18_000_000,
            "actual_spend_vnd": 17_900_000,
            "orders": 190,
            "revenue_vnd": 96_900_000,
            "cogs_ops_vnd": 33_915_000,
        },
    ],
    "sku_inventory": [
        {
            "sku": "HTPM-DK01",
            "name": "Viên Uống Điều Kinh Hằng Thu (Hộp 30v)",
            "category": "Chăm sóc nội tiết",
            "retail_price_vnd": 580_000,
            "unit_cost_vnd": 195_000,
            "stock_qty": 420,
            "avg_daily_sales": 24.5,
            "safety_stock": 350,
        },
        {
            "sku": "HTPM-PK02",
            "name": "Viên Đặt Phụ Khoa Hằng Thu Plus",
            "category": "Chăm sóc phụ khoa",
            "retail_price_vnd": 650_000,
            "unit_cost_vnd": 215_000,
            "stock_qty": 180,
            "avg_daily_sales": 19.0,
            "safety_stock": 260,
        },
        {
            "sku": "HTPM-DD03",
            "name": "Dung Dịch Vệ Sinh Thảo Mộc Cao Cấp",
            "category": "Vệ sinh hằng ngày",
            "retail_price_vnd": 320_000,
            "unit_cost_vnd": 98_000,
            "stock_qty": 760,
            "avg_daily_sales": 32.0,
            "safety_stock": 400,
        },
        {
            "sku": "HTPM-NT04",
            "name": "Tinh Chất Sâm Tố Nữ Collagen Gold",
            "category": "Làm đẹp da & nội tiết",
            "retail_price_vnd": 790_000,
            "unit_cost_vnd": 265_000,
            "stock_qty": 95,
            "avg_daily_sales": 14.5,
            "safety_stock": 200,
        },
        {
            "sku": "HTPM-CB05",
            "name": "Combo Chăm Sóc Toàn Diện Tuổi 25+",
            "category": "Combo chiến lược",
            "retail_price_vnd": 1_290_000,
            "unit_cost_vnd": 410_000,
            "stock_qty": 240,
            "avg_daily_sales": 18.0,
            "safety_stock": 220,
        },
    ],
    "video_schedule": [
        {
            "code": "VID-01",
            "title": "261119 HTPM 5 sản phẩm tuổi 25 final.mp4",
            "format": "9:16 Dọc",
            "channel": "TikTok Ads",
            "owner": "Team Dựng K6",
            "due_date": "2026-11-19",
            "duration_sec": 58,
            "cut_count": 24,
            "status": "QC PASS",
            "prod_cost_vnd": 4_500_000,
            "notes": "Đã ký .qc_pass.json | -14.0 LUFS | 0% lặp từ",
        },
        {
            "code": "VID-02",
            "title": "261121 HTPM bí quyết điều kinh tự nhiên final.mp4",
            "format": "9:16 Dọc",
            "channel": "TikTok Ads",
            "owner": "Team Talking-Head",
            "due_date": "2026-11-21",
            "duration_sec": 64,
            "cut_count": 21,
            "status": "QC PASS",
            "prod_cost_vnd": 4_800_000,
            "notes": "Khóa SKU thật SP_DIEUKINH_CUTOUT.png",
        },
        {
            "code": "VID-03",
            "title": "261123 HTPM TVC phụ khoa thương hiệu ngang final.mp4",
            "format": "16:9 Ngang",
            "channel": "YouTube Ads",
            "owner": "Team HyperFrames",
            "due_date": "2026-11-23",
            "duration_sec": 45,
            "cut_count": 19,
            "status": "QC PASS",
            "prod_cost_vnd": 9_200_000,
            "notes": "Xuất riêng Ngang\\ 1920x1080 @ 24fps + 3D Gold Bling",
        },
        {
            "code": "VID-04",
            "title": "261125 HTPM hỏi đáp dấu hiệu nội tiết kém final.mp4",
            "format": "9:16 Dọc",
            "channel": "Facebook Reels Ads",
            "owner": "Team Talking-Head",
            "due_date": "2026-11-25",
            "duration_sec": 52,
            "cut_count": 18,
            "status": "Chờ QC",
            "prod_cost_vnd": 4_200_000,
            "notes": "Đang chạy video_qc_gate.py inspect",
        },
        {
            "code": "VID-05",
            "title": "261127 HTPM combo chăm sóc toàn diện ưu đãi final.mp4",
            "format": "9:16 Dọc",
            "channel": "Facebook Reels Ads",
            "owner": "Team Ads Conversion",
            "due_date": "2026-11-27",
            "duration_sec": 42,
            "cut_count": 26,
            "status": "Đang dựng",
            "prod_cost_vnd": 5_100_000,
            "notes": "Mix -11.0 LUFS chuẩn Reels Ads chuyển đổi",
        },
        {
            "code": "VID-06",
            "title": "261129 HTPM câu chuyện khách hàng phục hồi final.mp4",
            "format": "16:9 Ngang",
            "channel": "YouTube Ads",
            "owner": "Team AI Flow",
            "due_date": "2026-11-29",
            "duration_sec": 75,
            "cut_count": 28,
            "status": "Đang quay/AI",
            "prod_cost_vnd": 7_500_000,
            "notes": "Đang xuất clip Google Flow Ingredients 16:9",
        },
        {
            "code": "VID-07",
            "title": "261130 HTPM review chân thực dung dịch thảo mộc final.mp4",
            "format": "9:16 Dọc",
            "channel": "Shopee Ads",
            "owner": "Team Dựng K6",
            "due_date": "2026-11-30",
            "duration_sec": 38,
            "cut_count": 16,
            "status": "Chưa bắt đầu",
            "prod_cost_vnd": 3_600_000,
            "notes": "Đã chốt kịch bản 3-Hook",
        },
    ],
}

VIDEO_STATUS_ORDER = ["QC PASS", "Chờ QC", "Đang dựng", "Đang quay/AI", "Chưa bắt đầu"]


# =============================================================================
# 2. TIỆN ÍCH CHUYỂN ĐỔI CÔNG THỨC A1 -> R1C1 (CHO FALLBACK SPREADSHEETML)
# =============================================================================

_CELL_REF_RE = re.compile(
    r"(?P<sheet>(?:'[^']+'|[A-Za-z0-9_]+)!)?(?P<col_abs>\$?)(?P<col>[A-Z]{1,3})(?P<row_abs>\$?)(?P<row>[0-9]+)"
)


def _col_letters_to_idx(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx


def _convert_formula_a1_to_r1c1(formula: str, cur_row: int, cur_col: int) -> str:
    """Chuyển đổi an toàn công thức Excel A1 sang R1C1 (giữ nguyên chuỗi trong dấu ngoặc kép)."""
    if not formula.startswith("="):
        return formula

    # Tách theo chuỗi trích dẫn "..." để không chạm vào chữ bên trong ngoặc kép
    parts = re.split(r'("(?:[^"]|"")*")', formula)
    out_parts: List[str] = []

    def _repl(m: re.Match[str]) -> str:
        sheet = m.group("sheet") or ""
        col_abs = m.group("col_abs") == "$"
        col_idx = _col_letters_to_idx(m.group("col"))
        row_abs = m.group("row_abs") == "$"
        row_idx = int(m.group("row"))

        r_part = f"R{row_idx}" if row_abs else (f"R[{row_idx - cur_row}]" if row_idx != cur_row else "R")
        c_part = f"C{col_idx}" if col_abs else (f"C[{col_idx - cur_col}]" if col_idx != cur_col else "C")
        return f"{sheet}{r_part}{c_part}"

    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            # Nội dung chuỗi literal "..."
            out_parts.append(part)
        else:
            out_parts.append(_CELL_REF_RE.sub(_repl, part))
    return "".join(out_parts)


def _parse_iso_date(val: Any) -> Any:
    if isinstance(val, (dt.date, dt.datetime)):
        return val
    if isinstance(val, str):
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                return dt.datetime.strptime(val.strip(), fmt).date()
            except ValueError:
                continue
    return str(val or "")


# =============================================================================
# 3. DỰNG CẤU TRÚC MÔ HÌNH BẢNG TÍNH CHUẨN (DÙNG CHUNG CHO OPENPYXL & XML FALLBACK)
# =============================================================================

FMT_VND = '#,##0" ₫"'
FMT_INT = "#,##0"
FMT_DEC1 = "#,##0.0"
FMT_PCT = "0.0%"
FMT_ROAS = '0.00"x"'
FMT_DAYS = '0.0" ngày"'
FMT_DATE = "dd/mm/yyyy"


def _normalize_data(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    data = json.loads(json.dumps(DEFAULT_STUDIO_DATA))
    if not raw:
        return data
    for key in ("brand", "period", "prepared_by"):
        if raw.get(key):
            data[key] = str(raw[key])
    for list_key in ("ads_campaigns", "sku_inventory", "video_schedule"):
        if isinstance(raw.get(list_key), list) and len(raw[list_key]) > 0:
            data[list_key] = raw[list_key]
    return data


def build_workbook_model(raw_data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Xây dựng mô hình trung gian của toàn bộ 4 sheet kèm vị trí dòng/cột,
    công thức Excel động, style token và định dạng số học chuẩn VNĐ.
    """
    data = _normalize_data(raw_data)
    brand = data["brand"]
    period = data["period"]
    prepared_by = data["prepared_by"]
    ads = data["ads_campaigns"]
    skus = data["sku_inventory"]
    vids = data["video_schedule"]

    # Thứ tự kênh duy nhất giữ nguyên thứ tự xuất hiện
    channels: List[str] = []
    for c in ads:
        ch = str(c.get("channel", "Khác")).strip() or "Khác"
        if ch not in channels:
            channels.append(ch)
    if not channels:
        channels = ["TikTok Ads", "Facebook Reels Ads"]

    ads_start = 5
    ads_last = ads_start + len(ads) - 1
    ads_tot = ads_last + 1

    sku_start = 5
    sku_last = sku_start + len(skus) - 1
    sku_tot = sku_last + 1

    vid_start = 5
    vid_last = vid_start + len(vids) - 1
    vid_tot = vid_last + 1

    # -------------------------------------------------------------------------
    # SHEET 2: Ngan_Sach_Ads_ROAS
    # -------------------------------------------------------------------------
    ads_rows: List[List[Tuple[Any, str, Optional[str]]]] = []
    # Mỗi ô: (value, style_kind, num_fmt)
    ads_headers = [
        "Mã CD",
        "Kênh Chạy Ads",
        "Chiến Dịch / Nhóm Nội Dung",
        "Ngân Sách KH (VNĐ)",
        "Chi Phí Thực Tế (VNĐ)",
        "Số Đơn Hàng",
        "Doanh Thu Ads (VNĐ)",
        "Giá Vốn & Vận Hành (VNĐ)",
        "ROAS Thực Tế",
        "CPA / Đơn (VNĐ)",
        "Lợi Nhuận Sau Ads (VNĐ)",
        "Biên LN (%)",
        "Tỷ Lệ Giải Ngân",
        "Đánh Giá Hiệu Suất",
    ]
    for i, item in enumerate(ads):
        r = ads_start + i
        ads_rows.append(
            [
                (str(item.get("code", f"ADS-{i+1:02d}")), "text_center", None),
                (str(item.get("channel", "Khác")), "text", None),
                (str(item.get("campaign", "")), "text", None),
                (float(item.get("planned_budget_vnd", 0)), "input_num", FMT_VND),
                (float(item.get("actual_spend_vnd", 0)), "input_num", FMT_VND),
                (int(item.get("orders", 0)), "input_num", FMT_INT),
                (float(item.get("revenue_vnd", 0)), "input_num", FMT_VND),
                (float(item.get("cogs_ops_vnd", 0)), "input_num", FMT_VND),
                (f"=IFERROR(G{r}/E{r},0)", "formula_bold", FMT_ROAS),
                (f"=IFERROR(E{r}/F{r},0)", "formula", FMT_VND),
                (f"=G{r}-E{r}-H{r}", "formula_bold", FMT_VND),
                (f"=IFERROR(K{r}/G{r},0)", "formula", FMT_PCT),
                (f"=IFERROR(E{r}/D{r},0)", "formula", FMT_PCT),
                (
                    f'=IF(E{r}=0,"Chưa chạy",IF(I{r}>=4,"Xuất sắc",IF(I{r}>=2.5,"Đạt chuẩn","Cần tối ưu")))',
                    "status",
                    None,
                ),
            ]
        )

    ads_total_row = [
        ("TỔNG CỘNG", "total_left", None),
        (f'=COUNTA(A{ads_start}:A{ads_last})&" chiến dịch"', "total_center", None),
        ("Tổng hợp hiệu suất toàn chiến dịch", "total_left", None),
        (f"=SUM(D{ads_start}:D{ads_last})", "total_num", FMT_VND),
        (f"=SUM(E{ads_start}:E{ads_last})", "total_num", FMT_VND),
        (f"=SUM(F{ads_start}:F{ads_last})", "total_num", FMT_INT),
        (f"=SUM(G{ads_start}:G{ads_last})", "total_num", FMT_VND),
        (f"=SUM(H{ads_start}:H{ads_last})", "total_num", FMT_VND),
        (f"=IFERROR(G{ads_tot}/E{ads_tot},0)", "total_num", FMT_ROAS),
        (f"=IFERROR(E{ads_tot}/F{ads_tot},0)", "total_num", FMT_VND),
        (f"=SUM(K{ads_start}:K{ads_last})", "total_num", FMT_VND),
        (f"=IFERROR(K{ads_tot}/G{ads_tot},0)", "total_num", FMT_PCT),
        (f"=IFERROR(E{ads_tot}/D{ads_tot},0)", "total_num", FMT_PCT),
        (
            f'=COUNTIF(N{ads_start}:N{ads_last},"Xuất sắc")&" Xuất sắc | "&COUNTIF(N{ads_start}:N{ads_last},"Đạt chuẩn")&" Đạt"',
            "total_center",
            None,
        ),
    ]

    # -------------------------------------------------------------------------
    # SHEET 3: Ton_Kho_SKU
    # -------------------------------------------------------------------------
    sku_headers = [
        "Mã SKU",
        "Tên Sản Phẩm",
        "Nhóm Hàng",
        "Giá Bán Niêm Yết (VNĐ)",
        "Giá Vốn Đơn Vị (VNĐ)",
        "Tồn Kho Hiện Tại",
        "Bán BQ / Ngày",
        "Định Mức An Toàn",
        "Giá Trị Tồn Kho (VNĐ)",
        "Số Ngày Đủ Bán (DOS)",
        "Trạng Thái Tồn Kho",
        "Đề Xuất Nhập Thêm",
        "Dự Toán Chi Phí Nhập (VNĐ)",
    ]
    sku_rows: List[List[Tuple[Any, str, Optional[str]]]] = []
    for i, item in enumerate(skus):
        r = sku_start + i
        sku_rows.append(
            [
                (str(item.get("sku", f"SKU-{i+1:02d}")), "text_center", None),
                (str(item.get("name", "")), "text", None),
                (str(item.get("category", "")), "text", None),
                (float(item.get("retail_price_vnd", 0)), "input_num", FMT_VND),
                (float(item.get("unit_cost_vnd", 0)), "input_num", FMT_VND),
                (int(item.get("stock_qty", 0)), "input_num", FMT_INT),
                (float(item.get("avg_daily_sales", 0)), "input_num", FMT_DEC1),
                (int(item.get("safety_stock", 0)), "input_num", FMT_INT),
                (f"=F{r}*E{r}", "formula_bold", FMT_VND),
                (f"=IFERROR(F{r}/G{r},0)", "formula", FMT_DAYS),
                (
                    f'=IF(F{r}<=0,"Hết hàng",IF(F{r}<H{r},"Cần nhập gấp",IF(J{r}<14,"Cảnh báo thấp","An toàn")))',
                    "status",
                    None,
                ),
                (f"=IF(F{r}<H{r}*1.5,ROUNDUP(H{r}*1.5-F{r},0),0)", "formula", FMT_INT),
                (f"=L{r}*E{r}", "formula_bold", FMT_VND),
            ]
        )

    sku_total_row = [
        ("TỔNG CỘNG", "total_left", None),
        (f'=COUNTA(A{sku_start}:A{sku_last})&" mã SKU"', "total_center", None),
        ("Tổng hợp toàn kho", "total_left", None),
        (f"=IFERROR(AVERAGE(D{sku_start}:D{sku_last}),0)", "total_num", FMT_VND),
        (f"=IFERROR(AVERAGE(E{sku_start}:E{sku_last}),0)", "total_num", FMT_VND),
        (f"=SUM(F{sku_start}:F{sku_last})", "total_num", FMT_INT),
        (f"=SUM(G{sku_start}:G{sku_last})", "total_num", FMT_DEC1),
        (f"=SUM(H{sku_start}:H{sku_last})", "total_num", FMT_INT),
        (f"=SUM(I{sku_start}:I{sku_last})", "total_num", FMT_VND),
        (f"=IFERROR(F{sku_tot}/G{sku_tot},0)", "total_num", FMT_DAYS),
        (
            f'=COUNTIF(K{sku_start}:K{sku_last},"An toàn")&"/"&COUNTA(A{sku_start}:A{sku_last})&" An toàn"',
            "total_center",
            None,
        ),
        (f"=SUM(L{sku_start}:L{sku_last})", "total_num", FMT_INT),
        (f"=SUM(M{sku_start}:M{sku_last})", "total_num", FMT_VND),
    ]

    # -------------------------------------------------------------------------
    # SHEET 4: Lich_San_Xuat_Video
    # -------------------------------------------------------------------------
    vid_headers = [
        "Mã Video",
        "Tên Video Thành Phẩm (Chuẩn YYMMDD)",
        "Định Dạng",
        "Kênh / Chiến Dịch",
        "Người Phụ Trách",
        "Ngày Giao Dự Kiến",
        "Thời Lượng (s)",
        "Số Cảnh (Cuts)",
        "Trạng Thái Sản Xuất",
        "Chi Phí SX (VNĐ)",
        "Đơn Giá / Giây (VNĐ)",
        "Cờ Nghiệm Thu QC",
        "Ghi Chú Kỹ Thuật",
    ]
    vid_rows: List[List[Tuple[Any, str, Optional[str]]]] = []
    for i, item in enumerate(vids):
        r = vid_start + i
        vid_rows.append(
            [
                (str(item.get("code", f"VID-{i+1:02d}")), "text_center", None),
                (str(item.get("title", "")), "text", None),
                (str(item.get("format", "9:16 Dọc")), "text_center", None),
                (str(item.get("channel", "")), "text", None),
                (str(item.get("owner", "")), "text", None),
                (_parse_iso_date(item.get("due_date", "")), "date_center", FMT_DATE),
                (int(item.get("duration_sec", 0)), "input_num", FMT_INT),
                (int(item.get("cut_count", 0)), "input_num", FMT_INT),
                (str(item.get("status", "Chưa bắt đầu")), "status", None),
                (float(item.get("prod_cost_vnd", 0)), "input_num", FMT_VND),
                (f"=IFERROR(J{r}/G{r},0)", "formula", FMT_VND),
                (
                    f'=IF(I{r}="QC PASS","Đạt giao khách",IF(I{r}="Chờ QC","Cần chạy video-qc-gate","Đang triển khai"))',
                    "status",
                    None,
                ),
                (str(item.get("notes", "")), "text", None),
            ]
        )

    vid_total_row = [
        ("TỔNG CỘNG", "total_left", None),
        (f'=COUNTA(A{vid_start}:A{vid_last})&" video"', "total_center", None),
        (
            f'=COUNTIF(C{vid_start}:C{vid_last},"9:16*")&" Dọc | "&COUNTIF(C{vid_start}:C{vid_last},"16:9*")&" Ngang"',
            "total_center",
            None,
        ),
        ("Toàn lịch sản xuất", "total_left", None),
        ("", "total_left", None),
        ("", "total_center", None),
        (f"=SUM(G{vid_start}:G{vid_last})", "total_num", FMT_INT),
        (f"=SUM(H{vid_start}:H{vid_last})", "total_num", FMT_INT),
        (f'=COUNTIF(I{vid_start}:I{vid_last},"QC PASS")&" PASS"', "total_center", None),
        (f"=SUM(J{vid_start}:J{vid_last})", "total_num", FMT_VND),
        (f"=IFERROR(J{vid_tot}/G{vid_tot},0)", "total_num", FMT_VND),
        (
            f'=IFERROR(COUNTIF(I{vid_start}:I{vid_last},"QC PASS")/COUNTA(A{vid_start}:A{vid_last}),0)',
            "total_num",
            FMT_PCT,
        ),
        ("Tỷ lệ Video hoàn thiện QC PASS", "total_left", None),
    ]

    # -------------------------------------------------------------------------
    # SHEET 1: Tong_Quan_KPI (Summary liên kết động 100%)
    # -------------------------------------------------------------------------
    kpi_rows: List[List[Tuple[Any, str, Optional[str]]]] = [
        # Row 6..19
        [
            (1, "text_center", FMT_INT),
            ("Ngân Sách & Ads", "text", None),
            ("Tổng Ngân Sách Ads Kế Hoạch", "text_bold", None),
            (f"='Ngan_Sach_Ads_ROAS'!D{ads_tot}", "formula_bold", FMT_VND),
            ("VNĐ", "text_center", None),
            ("Ngan_Sach_Ads_ROAS", "text_muted", None),
            ("Đã phân bổ", "status", None),
            ("Tổng ngân sách dự kiến toàn kỳ", "text_muted", None),
        ],
        [
            (2, "text_center", FMT_INT),
            ("Ngân Sách & Ads", "text", None),
            ("Tổng Chi Phí Ads Thực Tế", "text_bold", None),
            (f"='Ngan_Sach_Ads_ROAS'!E{ads_tot}", "formula_bold", FMT_VND),
            ("VNĐ", "text_center", None),
            ("Ngan_Sach_Ads_ROAS", "text_muted", None),
            ("=IF(D7<=D6,\"Trong hạn mức\",\"Vượt ngân sách\")", "status", None),
            ("Chi tiêu thực tế đã ghi nhận", "text_muted", None),
        ],
        [
            (3, "text_center", FMT_INT),
            ("Ngân Sách & Ads", "text", None),
            ("Tỷ Lệ Giải Ngân Ngân Sách", "text", None),
            ("=IFERROR(D7/D6,0)", "formula_bold", FMT_PCT),
            ("%", "text_center", None),
            ("Tính động", "text_muted", None),
            ('=IF(D8>=0.85,"Bám sát kế hoạch","Còn dư ngân sách")', "status", None),
            ("Chi phí thực tế / Ngân sách kế hoạch", "text_muted", None),
        ],
        [
            (4, "text_center", FMT_INT),
            ("Doanh Thu & ROAS", "text", None),
            ("Tổng Doanh Thu Từ Ads", "text_bold", None),
            (f"='Ngan_Sach_Ads_ROAS'!G{ads_tot}", "formula_bold", FMT_VND),
            ("VNĐ", "text_center", None),
            ("Ngan_Sach_Ads_ROAS", "text_muted", None),
            ("Ghi nhận thực tế", "status", None),
            ("Doanh thu trực tiếp từ các chiến dịch Ads", "text_muted", None),
        ],
        [
            (5, "text_center", FMT_INT),
            ("Doanh Thu & ROAS", "text", None),
            ("ROAS Tổng Hợp Toàn Chiến Dịch", "text_bold", None),
            ("=IFERROR(D9/D7,0)", "formula_bold", FMT_ROAS),
            ("Lần (x)", "text_center", None),
            ("Tính động", "text_muted", None),
            ('=IF(D10>=4,"Xuất sắc",IF(D10>=2.5,"Đạt mục tiêu","Cần tối ưu"))', "status", None),
            ("Doanh thu Ads / Chi phí Ads thực tế", "text_muted", None),
        ],
        [
            (6, "text_center", FMT_INT),
            ("Doanh Thu & ROAS", "text", None),
            ("Tổng Lợi Nhuận Gộp Sau Ads & COGS", "text_bold", None),
            (f"='Ngan_Sach_Ads_ROAS'!K{ads_tot}", "formula_bold", FMT_VND),
            ("VNĐ", "text_center", None),
            ("Ngan_Sach_Ads_ROAS", "text_muted", None),
            ('=IF(D11>0,"Có lãi ròng","Cảnh báo lỗ")', "status", None),
            ("Doanh thu - Chi phí Ads - Giá vốn vận hành", "text_muted", None),
        ],
        [
            (7, "text_center", FMT_INT),
            ("Doanh Thu & ROAS", "text", None),
            ("CPA Trung Bình / Đơn Hàng", "text", None),
            (f"=IFERROR(D7/'Ngan_Sach_Ads_ROAS'!F{ads_tot},0)", "formula_bold", FMT_VND),
            ("VNĐ/đơn", "text_center", None),
            ("Ngan_Sach_Ads_ROAS", "text_muted", None),
            ("Hiệu quả chuyển đổi", "status", None),
            ("Chi phí quảng cáo bình quân trên mỗi đơn hàng", "text_muted", None),
        ],
        [
            (8, "text_center", FMT_INT),
            ("Tồn Kho SKU", "text", None),
            ("Tổng Giá Trị Tồn Kho Hiện Tại (Giá Vốn)", "text_bold", None),
            (f"='Ton_Kho_SKU'!I{sku_tot}", "formula_bold", FMT_VND),
            ("VNĐ", "text_center", None),
            ("Ton_Kho_SKU", "text_muted", None),
            ("Đã định giá", "status", None),
            ("Tổng tồn kho × Giá vốn đơn vị", "text_muted", None),
        ],
        [
            (9, "text_center", FMT_INT),
            ("Tồn Kho SKU", "text", None),
            ("Số Mã SKU Cảnh Báo Nhập Gấp / Hết Hàng", "text", None),
            (
                f'=COUNTIF(\'Ton_Kho_SKU\'!K{sku_start}:K{sku_last},"Cần nhập gấp")+COUNTIF(\'Ton_Kho_SKU\'!K{sku_start}:K{sku_last},"Hết hàng")',
                "formula_bold",
                FMT_INT,
            ),
            ("Mã SKU", "text_center", None),
            ("Ton_Kho_SKU", "text_muted", None),
            ('=IF(D14>0,"Cần bổ sung kho ngay","Kho an toàn")', "status", None),
            ("Tự động đếm SKU dưới định mức tồn an toàn", "text_muted", None),
        ],
        [
            (10, "text_center", FMT_INT),
            ("Tồn Kho SKU", "text", None),
            ("Dự Toán Ngân Sách Nhập Bổ Sung Kho", "text", None),
            (f"='Ton_Kho_SKU'!M{sku_tot}", "formula_bold", FMT_VND),
            ("VNĐ", "text_center", None),
            ("Ton_Kho_SKU", "text_muted", None),
            ('=IF(D15>0,"Lập PO nhập hàng","Không cần nhập")', "status", None),
            ("Số lượng đề xuất nhập × Giá vốn đơn vị", "text_muted", None),
        ],
        [
            (11, "text_center", FMT_INT),
            ("Sản Xuất Video", "text", None),
            ("Tổng Số Video Trong Kế Hoạch", "text", None),
            (f"=COUNTA('Lich_San_Xuat_Video'!A{vid_start}:A{vid_last})", "formula_bold", FMT_INT),
            ("Video", "text_center", None),
            ("Lich_San_Xuat_Video", "text_muted", None),
            ("Đã lên lịch", "status", None),
            ("Tổng số đầu mục video ngang & dọc", "text_muted", None),
        ],
        [
            (12, "text_center", FMT_INT),
            ("Sản Xuất Video", "text", None),
            ("Số Video Đã Đạt Chuẩn QC PASS", "text_bold", None),
            (f'=COUNTIF(\'Lich_San_Xuat_Video\'!I{vid_start}:I{vid_last},"QC PASS")', "formula_bold", FMT_INT),
            ("Video", "text_center", None),
            ("Lich_San_Xuat_Video", "text_muted", None),
            ("Sẵn sàng phát hành", "status", None),
            ("Đã vượt qua trạm video-qc-gate & ký .qc_pass.json", "text_muted", None),
        ],
        [
            (13, "text_center", FMT_INT),
            ("Sản Xuất Video", "text", None),
            ("Tỷ Lệ Hoàn Thành QC Video", "text", None),
            ("=IFERROR(D17/D16,0)", "formula_bold", FMT_PCT),
            ("%", "text_center", None),
            ("Tính động", "text_muted", None),
            ('=IF(D18>=0.8,"Đúng tiến độ","Cần đẩy nhanh QC")', "status", None),
            ("Video QC PASS / Tổng số Video kế hoạch", "text_muted", None),
        ],
        [
            (14, "text_center", FMT_INT),
            ("Sản Xuất Video", "text", None),
            ("Tổng Ngân Sách Sản Xuất Video", "text", None),
            (f"='Lich_San_Xuat_Video'!J{vid_tot}", "formula_bold", FMT_VND),
            ("VNĐ", "text_center", None),
            ("Lich_San_Xuat_Video", "text_muted", None),
            (
                f'=IFERROR(D19/D7,0)',
                "formula",
                FMT_PCT,
            ),
            ("Cột Trạng Thái hiển thị Tỷ trọng Chi phí SX / Chi phí Ads", "text_muted", None),
        ],
    ]

    # Bảng 2 trên Tong_Quan_KPI: Phân bổ theo kênh Ads
    ch_section_row = 21
    ch_header_row = 22
    ch_start = 23
    ch_last = ch_start + len(channels) - 1
    ch_tot = ch_last + 1

    channel_rows: List[List[Tuple[Any, str, Optional[str]]]] = []
    for idx, ch_name in enumerate(channels):
        r = ch_start + idx
        channel_rows.append(
            [
                (ch_name, "text_bold", None),
                (f"=COUNTIF('Ngan_Sach_Ads_ROAS'!$B${ads_start}:$B${ads_last},A{r})", "formula", FMT_INT),
                (
                    f"=SUMIF('Ngan_Sach_Ads_ROAS'!$B${ads_start}:$B${ads_last},A{r},'Ngan_Sach_Ads_ROAS'!$D${ads_start}:$D${ads_last})",
                    "formula",
                    FMT_VND,
                ),
                (
                    f"=SUMIF('Ngan_Sach_Ads_ROAS'!$B${ads_start}:$B${ads_last},A{r},'Ngan_Sach_Ads_ROAS'!$E${ads_start}:$E${ads_last})",
                    "formula",
                    FMT_VND,
                ),
                (
                    f"=SUMIF('Ngan_Sach_Ads_ROAS'!$B${ads_start}:$B${ads_last},A{r},'Ngan_Sach_Ads_ROAS'!$F${ads_start}:$F${ads_last})",
                    "formula",
                    FMT_INT,
                ),
                (
                    f"=SUMIF('Ngan_Sach_Ads_ROAS'!$B${ads_start}:$B${ads_last},A{r},'Ngan_Sach_Ads_ROAS'!$G${ads_start}:$G${ads_last})",
                    "formula_bold",
                    FMT_VND,
                ),
                (f"=IFERROR(F{r}/D{r},0)", "formula_bold", FMT_ROAS),
                (f"=IFERROR(F{r}/$F${ch_tot},0)", "formula", FMT_PCT),
            ]
        )

    channel_total_row = [
        ("TỔNG TOÀN KÊNH", "total_left", None),
        (f"=SUM(B{ch_start}:B{ch_last})", "total_num", FMT_INT),
        (f"=SUM(C{ch_start}:C{ch_last})", "total_num", FMT_VND),
        (f"=SUM(D{ch_start}:D{ch_last})", "total_num", FMT_VND),
        (f"=SUM(E{ch_start}:E{ch_last})", "total_num", FMT_INT),
        (f"=SUM(F{ch_start}:F{ch_last})", "total_num", FMT_VND),
        (f"=IFERROR(F{ch_tot}/D{ch_tot},0)", "total_num", FMT_ROAS),
        (f"=SUM(H{ch_start}:H{ch_last})", "total_num", FMT_PCT),
    ]

    # Bảng 3 trên Tong_Quan_KPI: Phân bổ Video theo Trạng thái
    st_section_row = ch_tot + 2
    st_header_row = st_section_row + 1
    st_start = st_header_row + 1
    st_last = st_start + len(VIDEO_STATUS_ORDER) - 1
    st_tot = st_last + 1

    status_rows: List[List[Tuple[Any, str, Optional[str]]]] = []
    for idx, st_label in enumerate(VIDEO_STATUS_ORDER):
        r = st_start + idx
        status_rows.append(
            [
                (st_label, "text_bold", None),
                (f"=COUNTIF('Lich_San_Xuat_Video'!$I${vid_start}:$I${vid_last},A{r})", "formula_bold", FMT_INT),
                (f"=IFERROR(B{r}/$B${st_tot},0)", "formula", FMT_PCT),
                (
                    f"=SUMIF('Lich_San_Xuat_Video'!$I${vid_start}:$I${vid_last},A{r},'Lich_San_Xuat_Video'!$J${vid_start}:$J${vid_last})",
                    "formula",
                    FMT_VND,
                ),
                (
                    f"=SUMIF('Lich_San_Xuat_Video'!$I${vid_start}:$I${vid_last},A{r},'Lich_San_Xuat_Video'!$G${vid_start}:$G${vid_last})",
                    "formula",
                    FMT_INT,
                ),
                (
                    f"=SUMIF('Lich_San_Xuat_Video'!$I${vid_start}:$I${vid_last},A{r},'Lich_San_Xuat_Video'!$H${vid_start}:$H${vid_last})",
                    "formula",
                    FMT_INT,
                ),
                (f"=IFERROR(D{r}/B{r},0)", "formula", FMT_VND),
                (
                    f'=IF(A{r}="QC PASS","Đủ điều kiện bàn giao",IF(A{r}="Chờ QC","Ưu tiên duyệt gấp","Theo dõi tiến độ"))',
                    "text_muted",
                    None,
                ),
            ]
        )

    status_total_row = [
        ("TỔNG TIẾN ĐỘ VIDEO", "total_left", None),
        (f"=SUM(B{st_start}:B{st_last})", "total_num", FMT_INT),
        (f"=SUM(C{st_start}:C{st_last})", "total_num", FMT_PCT),
        (f"=SUM(D{st_start}:D{st_last})", "total_num", FMT_VND),
        (f"=SUM(E{st_start}:E{st_last})", "total_num", FMT_INT),
        (f"=SUM(F{st_start}:F{st_last})", "total_num", FMT_INT),
        (f"=IFERROR(D{st_tot}/B{st_tot},0)", "total_num", FMT_VND),
        ("100% đồng bộ trực tiếp từ sheet Lịch Sản Xuất", "total_left", None),
    ]

    return {
        "meta": {"brand": brand, "period": period, "prepared_by": prepared_by},
        "summary": {
            "kpi_rows": kpi_rows,
            "ch_section_row": ch_section_row,
            "ch_header_row": ch_header_row,
            "ch_start": ch_start,
            "ch_last": ch_last,
            "ch_tot": ch_tot,
            "channel_rows": channel_rows,
            "channel_total_row": channel_total_row,
            "st_section_row": st_section_row,
            "st_header_row": st_header_row,
            "st_start": st_start,
            "st_last": st_last,
            "st_tot": st_tot,
            "status_rows": status_rows,
            "status_total_row": status_total_row,
        },
        "ads": {
            "headers": ads_headers,
            "rows": ads_rows,
            "total_row": ads_total_row,
            "start": ads_start,
            "last": ads_last,
            "tot": ads_tot,
        },
        "sku": {
            "headers": sku_headers,
            "rows": sku_rows,
            "total_row": sku_total_row,
            "start": sku_start,
            "last": sku_last,
            "tot": sku_tot,
        },
        "video": {
            "headers": vid_headers,
            "rows": vid_rows,
            "total_row": vid_total_row,
            "start": vid_start,
            "last": vid_last,
            "tot": vid_tot,
        },
    }


# =============================================================================
# 4. ENGINE A: XUẤT .XLSX CHUẨN AGENCY BẰNG OPENPYXL
# =============================================================================


def _export_openpyxl(model: Dict[str, Any], out_path: Path) -> Path:
    wb = openpyxl.Workbook()
    # Xóa sheet mặc định sau khi tạo sheet đầu tiên
    ws_kpi = wb.active
    ws_kpi.title = "Tong_Quan_KPI"
    ws_ads = wb.create_sheet("Ngan_Sach_Ads_ROAS")
    ws_sku = wb.create_sheet("Ton_Kho_SKU")
    ws_vid = wb.create_sheet("Lich_San_Xuat_Video")

    # Bảng màu Agency V7 (Navy - Gold - Soft Slate)
    NAVY = "0F1E3A"
    NAVY_MID = "1C355E"
    GOLD_SOFT = "FBF5E6"
    ZEBRA = "F6F8FB"
    WHITE = "FFFFFF"
    TOTAL_BG = "E8EEF7"
    BORDER_CLR = "CBD5E1"
    BORDER_DARK = "0F1E3A"
    INPUT_BLUE = "0B4DA2"
    DARK_TEXT = "1E293B"
    MUTED_TEXT = "64748B"

    thin_side = Side(style="thin", color=BORDER_CLR)
    med_navy = Side(style="medium", color=BORDER_DARK)
    double_navy = Side(style="double", color=BORDER_DARK)

    border_data = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    border_header = Border(left=thin_side, right=thin_side, top=med_navy, bottom=med_navy)
    border_total = Border(left=thin_side, right=thin_side, top=thin_side, bottom=double_navy)

    fill_title = PatternFill("solid", fgColor=NAVY)
    fill_subtitle = PatternFill("solid", fgColor=GOLD_SOFT)
    fill_section = PatternFill("solid", fgColor=NAVY_MID)
    fill_header = PatternFill("solid", fgColor="1E3A5F")
    fill_zebra = PatternFill("solid", fgColor=ZEBRA)
    fill_white = PatternFill("solid", fgColor=WHITE)
    fill_total = PatternFill("solid", fgColor=TOTAL_BG)

    font_title = Font(name="Calibri", size=14, bold=True, color=WHITE)
    font_sub = Font(name="Calibri", size=10, italic=True, color=NAVY)
    font_sec = Font(name="Calibri", size=11, bold=True, color=WHITE)
    font_hdr = Font(name="Calibri", size=10, bold=True, color=WHITE)
    font_text = Font(name="Calibri", size=10, bold=False, color=DARK_TEXT)
    font_text_bold = Font(name="Calibri", size=10, bold=True, color=DARK_TEXT)
    font_muted = Font(name="Calibri", size=9.5, italic=True, color=MUTED_TEXT)
    font_input = Font(name="Calibri", size=10, bold=False, color=INPUT_BLUE)
    font_formula = Font(name="Calibri", size=10, bold=False, color=DARK_TEXT)
    font_formula_bold = Font(name="Calibri", size=10, bold=True, color=NAVY)
    font_total = Font(name="Calibri", size=10, bold=True, color=NAVY)

    def _style_cell(cell, kind: str, num_fmt: Optional[str], is_alt: bool) -> None:
        if num_fmt:
            cell.number_format = num_fmt
        bg = fill_zebra if is_alt else fill_white
        if kind.startswith("total_"):
            cell.font = font_total
            cell.fill = fill_total
            cell.border = border_total
            if kind == "total_num":
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif kind == "total_center":
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")
            return

        cell.fill = bg
        cell.border = border_data
        if kind == "input_num":
            cell.font = font_input
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif kind == "formula":
            cell.font = font_formula
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif kind == "formula_bold":
            cell.font = font_formula_bold
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif kind == "text_bold":
            cell.font = font_text_bold
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        elif kind == "text_center":
            cell.font = font_text
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif kind == "date_center":
            cell.font = font_input
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif kind == "status":
            cell.font = font_text_bold
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif kind == "text_muted":
            cell.font = font_muted
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        else:
            cell.font = font_text
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    def _write_banner(ws, max_col: int, title: str, subtitle: str) -> None:
        end_col = get_column_letter(max_col)
        ws.merge_cells(f"A1:{end_col}1")
        ws["A1"] = title
        ws["A1"].font = font_title
        ws["A1"].fill = fill_title
        ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws.row_dimensions[1].height = 30

        ws.merge_cells(f"A2:{end_col}2")
        ws["A2"] = subtitle
        ws["A2"].font = font_sub
        ws["A2"].fill = fill_subtitle
        ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws.row_dimensions[2].height = 20
        ws.row_dimensions[3].height = 8

    def _write_detail_sheet(
        ws,
        tab_color: str,
        title: str,
        subtitle: str,
        headers: List[str],
        rows: List[List[Tuple[Any, str, Optional[str]]]],
        total_row: List[Tuple[Any, str, Optional[str]]],
        widths: List[float],
    ) -> None:
        ws.sheet_properties.tabColor = tab_color
        ws.views.sheetView[0].showGridLines = True
        _write_banner(ws, len(headers), title, subtitle)

        # Dòng 4: Tiêu đề cột
        ws.row_dimensions[4].height = 28
        for c_idx, h_text in enumerate(headers, start=1):
            cell = ws.cell(row=4, column=c_idx, value=h_text)
            cell.font = font_hdr
            cell.fill = fill_header
            cell.border = border_header
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        # Dòng dữ liệu bắt đầu từ dòng 5
        for r_off, row_vals in enumerate(rows):
            r_idx = 5 + r_off
            ws.row_dimensions[r_idx].height = 22
            is_alt = (r_off % 2 == 1)
            for c_idx, (val, kind, num_fmt) in enumerate(row_vals, start=1):
                cell = ws.cell(row=r_idx, column=c_idx, value=val)
                _style_cell(cell, kind, num_fmt, is_alt)

        # Dòng tổng cộng
        tot_idx = 5 + len(rows)
        ws.row_dimensions[tot_idx].height = 25
        for c_idx, (val, kind, num_fmt) in enumerate(total_row, start=1):
            cell = ws.cell(row=tot_idx, column=c_idx, value=val)
            _style_cell(cell, kind, num_fmt, False)

        # Đóng băng dòng tiêu đề (Freeze Panes)
        ws.freeze_panes = "A5"
        ws.auto_filter.ref = f"A4:{get_column_letter(len(headers))}{tot_idx - 1}"

        # Độ rộng cột & thiết lập in ngang chuẩn A4
        for c_idx, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(c_idx)].width = w
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True

    meta = model["meta"]
    sub_common = f"Kỳ báo cáo: {meta['period']}  |  Đơn vị phụ trách: {meta['prepared_by']}  |  Tiền tệ: VNĐ (100% công thức động)"

    # 1. Sheet Ngan_Sach_Ads_ROAS
    _write_detail_sheet(
        ws_ads,
        tab_color="1D4ED8",
        title=f"KẾ HOẠCH NGÂN SÁCH ADS & HIỆU SUẤT ROAS — {meta['brand'].upper()}",
        subtitle=sub_common,
        headers=model["ads"]["headers"],
        rows=model["ads"]["rows"],
        total_row=model["ads"]["total_row"],
        widths=[11, 20, 36, 18, 18, 13, 19, 19, 13, 16, 19, 12, 14, 18],
    )

    # 2. Sheet Ton_Kho_SKU
    _write_detail_sheet(
        ws_sku,
        tab_color="0F766E",
        title=f"QUẢN LÝ TỒN KHO SKU & DỰ BÁO NHẬP HÀNG — {meta['brand'].upper()}",
        subtitle=sub_common,
        headers=model["sku"]["headers"],
        rows=model["sku"]["rows"],
        total_row=model["sku"]["total_row"],
        widths=[13, 36, 20, 18, 18, 15, 14, 15, 20, 16, 17, 16, 20],
    )

    # 3. Sheet Lich_San_Xuat_Video
    _write_detail_sheet(
        ws_vid,
        tab_color="B45309",
        title=f"LỊCH SẢN XUẤT VIDEO & NGHIỆM THU QC — {meta['brand'].upper()}",
        subtitle=sub_common,
        headers=model["video"]["headers"],
        rows=model["video"]["rows"],
        total_row=model["video"]["total_row"],
        widths=[11, 44, 13, 19, 18, 15, 13, 13, 16, 18, 17, 22, 34],
    )

    # 4. Sheet Tong_Quan_KPI (Dashboard)
    ws_kpi.sheet_properties.tabColor = NAVY
    ws_kpi.views.sheetView[0].showGridLines = True
    _write_banner(
        ws_kpi,
        8,
        f"TỔNG QUAN KPI TÀI CHÍNH, TỒN KHO & SẢN XUẤT VIDEO — {meta['brand'].upper()}",
        sub_common,
    )

    def _write_section_hdr(row_idx: int, text: str) -> None:
        ws_kpi.merge_cells(f"A{row_idx}:H{row_idx}")
        c = ws_kpi.cell(row=row_idx, column=1, value=text)
        c.font = font_sec
        c.fill = fill_section
        c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws_kpi.row_dimensions[row_idx].height = 24

    def _write_col_hdr(row_idx: int, headers: List[str]) -> None:
        ws_kpi.row_dimensions[row_idx].height = 26
        for c_idx, h in enumerate(headers, start=1):
            cell = ws_kpi.cell(row=row_idx, column=c_idx, value=h)
            cell.font = font_hdr
            cell.fill = fill_header
            cell.border = border_header
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Khối 1: Executive KPIs
    _write_section_hdr(4, "1. CHỈ SỐ ĐIỀU HÀNH CHÍNH (EXECUTIVE KPI SUMMARY)")
    _write_col_hdr(
        5,
        ["STT", "Nhóm Chỉ Số", "Chỉ Số KPI", "Giá Trị Hiện Tại", "Đơn Vị", "Nguồn Dữ Liệu", "Đánh Giá", "Ghi Chú"],
    )
    for idx, row_vals in enumerate(model["summary"]["kpi_rows"]):
        r_idx = 6 + idx
        ws_kpi.row_dimensions[r_idx].height = 22
        is_alt = (idx % 2 == 1)
        for c_idx, (val, kind, num_fmt) in enumerate(row_vals, start=1):
            cell = ws_kpi.cell(row=r_idx, column=c_idx, value=val)
            _style_cell(cell, kind, num_fmt, is_alt)

    # Khối 2: Kênh quảng cáo
    s = model["summary"]
    _write_section_hdr(s["ch_section_row"], "2. PHÂN BỔ NGÂN SÁCH & HIỆU SUẤT ROAS THEO KÊNH QUẢNG CÁO")
    _write_col_hdr(
        s["ch_header_row"],
        [
            "Kênh Quảng Cáo",
            "Số CD",
            "Ngân Sách KH (VNĐ)",
            "Chi Phí Thực Tế (VNĐ)",
            "Số Đơn",
            "Doanh Thu (VNĐ)",
            "ROAS Kênh",
            "Tỷ Trọng DT",
        ],
    )
    for idx, row_vals in enumerate(s["channel_rows"]):
        r_idx = s["ch_start"] + idx
        ws_kpi.row_dimensions[r_idx].height = 22
        for c_idx, (val, kind, num_fmt) in enumerate(row_vals, start=1):
            cell = ws_kpi.cell(row=r_idx, column=c_idx, value=val)
            _style_cell(cell, kind, num_fmt, idx % 2 == 1)
    ws_kpi.row_dimensions[s["ch_tot"]].height = 24
    for c_idx, (val, kind, num_fmt) in enumerate(s["channel_total_row"], start=1):
        cell = ws_kpi.cell(row=s["ch_tot"], column=c_idx, value=val)
        _style_cell(cell, kind, num_fmt, False)

    # Khối 3: Tiến độ video
    _write_section_hdr(s["st_section_row"], "3. PHÂN BỔ TIẾN ĐỘ SẢN XUẤT & KIỂM DUYỆT VIDEO THEO TRẠNG THÁI")
    _write_col_hdr(
        s["st_header_row"],
        [
            "Trạng Thái Video",
            "Số Lượng",
            "Tỷ Trọng (%)",
            "Chi Phí SX (VNĐ)",
            "Tổng Thời Lượng (s)",
            "Tổng Số Cuts",
            "Chi Phí TB / Video",
            "Hành Động Khuyến Nghị",
        ],
    )
    for idx, row_vals in enumerate(s["status_rows"]):
        r_idx = s["st_start"] + idx
        ws_kpi.row_dimensions[r_idx].height = 22
        for c_idx, (val, kind, num_fmt) in enumerate(row_vals, start=1):
            cell = ws_kpi.cell(row=r_idx, column=c_idx, value=val)
            _style_cell(cell, kind, num_fmt, idx % 2 == 1)
    ws_kpi.row_dimensions[s["st_tot"]].height = 24
    for c_idx, (val, kind, num_fmt) in enumerate(s["status_total_row"], start=1):
        cell = ws_kpi.cell(row=s["st_tot"], column=c_idx, value=val)
        _style_cell(cell, kind, num_fmt, False)

    # Biểu đồ cột so sánh Chi phí Ads & Doanh thu theo Kênh (đặt sạch phía dưới bảng 3)
    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "So Sánh Chi Phí Thực Tế & Doanh Thu Theo Kênh (VNĐ)"
    chart.y_axis.title = "VNĐ"
    chart.x_axis.title = "Kênh Quảng Cáo"
    chart.width = 24
    chart.height = 11
    data_ref = Reference(
        ws_kpi,
        min_col=4,
        max_col=6,
        min_row=s["ch_header_row"],
        max_row=s["ch_last"],
    )
    # Chỉ vẽ 2 chuỗi: Chi phí thực tế (col 4) và Doanh thu (col 6)
    spend_ref = Reference(ws_kpi, min_col=4, min_row=s["ch_header_row"], max_row=s["ch_last"])
    rev_ref = Reference(ws_kpi, min_col=6, min_row=s["ch_header_row"], max_row=s["ch_last"])
    cats_ref = Reference(ws_kpi, min_col=1, min_row=s["ch_start"], max_row=s["ch_last"])
    chart.add_data(spend_ref, titles_from_data=True)
    chart.add_data(rev_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    if len(chart.series) >= 2:
        chart.series[0].graphicalProperties.solidFill = "C8A24A"
        chart.series[1].graphicalProperties.solidFill = "0F1E3A"
    ws_kpi.add_chart(chart, f"A{s['st_tot'] + 2}")
    _ = data_ref

    ws_kpi.freeze_panes = "A6"
    for c_idx, w in enumerate([22, 20, 34, 21, 14, 21, 22, 34], start=1):
        ws_kpi.column_dimensions[get_column_letter(c_idx)].width = w
    ws_kpi.page_setup.orientation = ws_kpi.ORIENTATION_LANDSCAPE
    ws_kpi.page_setup.paperSize = ws_kpi.PAPERSIZE_A4
    ws_kpi.page_setup.fitToWidth = 1
    ws_kpi.page_setup.fitToHeight = 0
    ws_kpi.sheet_properties.pageSetUpPr.fitToPage = True

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out_path))
    return out_path


# =============================================================================
# 5. ENGINE B: FALLBACK SPREADSHEETML 2003 XML HỢP LỆ (KHÔNG CẦN OPENPYXL)
# =============================================================================


def _xml_style_id(kind: str, num_fmt: Optional[str]) -> str:
    if kind.startswith("total_"):
        if num_fmt == FMT_VND:
            return "sTotVnd"
        if num_fmt == FMT_PCT:
            return "sTotPct"
        if num_fmt == FMT_ROAS:
            return "sTotRoas"
        if num_fmt == FMT_DAYS:
            return "sTotDays"
        if num_fmt in (FMT_INT, FMT_DEC1):
            return "sTotNum"
        return "sTotText"
    if num_fmt == FMT_VND:
        return "sVndBold" if kind == "formula_bold" else ("sVndIn" if kind == "input_num" else "sVnd")
    if num_fmt == FMT_PCT:
        return "sPct"
    if num_fmt == FMT_ROAS:
        return "sRoas"
    if num_fmt == FMT_DAYS:
        return "sDays"
    if num_fmt == FMT_DATE:
        return "sDate"
    if num_fmt in (FMT_INT, FMT_DEC1):
        return "sNumIn" if kind == "input_num" else "sNum"
    if kind in ("text_center", "status"):
        return "sCenter"
    if kind == "text_bold":
        return "sBold"
    return "sText"


def _xml_cell(val: Any, kind: str, num_fmt: Optional[str], r_idx: int, c_idx: int) -> str:
    sid = _xml_style_id(kind, num_fmt)
    if isinstance(val, str) and val.startswith("="):
        r1c1 = xml_escape(_convert_formula_a1_to_r1c1(val, r_idx, c_idx), {'"': "&quot;"})
        dtype = "String" if kind in ("status", "total_center") and num_fmt is None else "Number"
        return f'      <Cell ss:StyleID="{sid}" ss:Formula="{r1c1}"><Data ss:Type="{dtype}">0</Data></Cell>'
    if isinstance(val, dt.date):
        iso = val.strftime("%Y-%m-%dT00:00:00.000")
        return f'      <Cell ss:StyleID="{sid}"><Data ss:Type="DateTime">{iso}</Data></Cell>'
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return f'      <Cell ss:StyleID="{sid}"><Data ss:Type="Number">{val}</Data></Cell>'
    return f'      <Cell ss:StyleID="{sid}"><Data ss:Type="String">{xml_escape(str(val or ""))}</Data></Cell>'


def _build_spreadsheetml_sheet(
    name: str,
    title: str,
    subtitle: str,
    max_col: int,
    freeze_row: int,
    rows_map: Dict[int, List[Tuple[Any, str, Optional[str]]]],
    section_rows: Dict[int, str],
    header_rows: Dict[int, List[str]],
    col_widths: List[float],
) -> str:
    lines: List[str] = [f'  <Worksheet ss:Name="{xml_escape(name)}">', "    <Table>"]
    for w in col_widths:
        lines.append(f'      <Column ss:AutoFitWidth="0" ss:Width="{w * 6.2:.1f}"/>')

    max_row = max([4] + list(rows_map.keys()) + list(section_rows.keys()) + list(header_rows.keys()))
    for r_idx in range(1, max_row + 1):
        if r_idx == 1:
            lines.append('    <Row ss:Height="28">')
            lines.append(
                f'      <Cell ss:MergeAcross="{max_col - 1}" ss:StyleID="sTitle">'
                f'<Data ss:Type="String">{xml_escape(title)}</Data></Cell>'
            )
            lines.append("    </Row>")
        elif r_idx == 2:
            lines.append('    <Row ss:Height="20">')
            lines.append(
                f'      <Cell ss:MergeAcross="{max_col - 1}" ss:StyleID="sSub">'
                f'<Data ss:Type="String">{xml_escape(subtitle)}</Data></Cell>'
            )
            lines.append("    </Row>")
        elif r_idx in section_rows:
            lines.append('    <Row ss:Height="24">')
            lines.append(
                f'      <Cell ss:MergeAcross="{max_col - 1}" ss:StyleID="sSec">'
                f'<Data ss:Type="String">{xml_escape(section_rows[r_idx])}</Data></Cell>'
            )
            lines.append("    </Row>")
        elif r_idx in header_rows:
            lines.append('    <Row ss:Height="26">')
            for h in header_rows[r_idx]:
                lines.append(f'      <Cell ss:StyleID="sHdr"><Data ss:Type="String">{xml_escape(h)}</Data></Cell>')
            lines.append("    </Row>")
        elif r_idx in rows_map:
            lines.append('    <Row ss:Height="22">')
            for c_idx, (val, kind, num_fmt) in enumerate(rows_map[r_idx], start=1):
                lines.append(_xml_cell(val, kind, num_fmt, r_idx, c_idx))
            lines.append("    </Row>")
        else:
            lines.append('    <Row ss:Height="10"/>')

    lines.append("    </Table>")
    lines.append("    <WorksheetOptions xmlns=\"urn:schemas-microsoft-com:office:excel\">")
    lines.append("      <FreezePanes/>")
    lines.append("      <FrozenNoSplit/>")
    lines.append(f"      <SplitHorizontal>{freeze_row}</SplitHorizontal>")
    lines.append(f"      <TopRowBottomPane>{freeze_row}</TopRowBottomPane>")
    lines.append("      <ActivePane>2</ActivePane>")
    lines.append("    </WorksheetOptions>")
    lines.append("  </Worksheet>")
    return "\n".join(lines)


def _export_spreadsheetml(model: Dict[str, Any], out_path: Path) -> Path:
    """Xuất tệp SpreadsheetML 2003 XML hợp lệ mở trực tiếp bằng Microsoft Excel."""
    meta = model["meta"]
    sub = f"Kỳ báo cáo: {meta['period']} | Đơn vị: {meta['prepared_by']} | Tiền tệ: VNĐ (100% công thức động)"

    styles_xml = """  <Styles>
    <Style ss:ID="Default" ss:Name="Normal"><Font ss:FontName="Calibri" ss:Size="10" ss:Color="#1E293B"/></Style>
    <Style ss:ID="sTitle"><Font ss:FontName="Calibri" ss:Size="13" ss:Bold="1" ss:Color="#FFFFFF"/><Interior ss:Color="#0F1E3A" ss:Pattern="Solid"/><Alignment ss:Vertical="Center"/></Style>
    <Style ss:ID="sSub"><Font ss:FontName="Calibri" ss:Size="10" ss:Italic="1" ss:Color="#0F1E3A"/><Interior ss:Color="#FBF5E6" ss:Pattern="Solid"/><Alignment ss:Vertical="Center"/></Style>
    <Style ss:ID="sSec"><Font ss:FontName="Calibri" ss:Size="11" ss:Bold="1" ss:Color="#FFFFFF"/><Interior ss:Color="#1C355E" ss:Pattern="Solid"/><Alignment ss:Vertical="Center"/></Style>
    <Style ss:ID="sHdr"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#FFFFFF"/><Interior ss:Color="#1E3A5F" ss:Pattern="Solid"/><Alignment ss:Horizontal="Center" ss:Vertical="Center" ss:WrapText="1"/></Style>
    <Style ss:ID="sText"><Alignment ss:Vertical="Center"/></Style>
    <Style ss:ID="sBold"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#1E293B"/><Alignment ss:Vertical="Center"/></Style>
    <Style ss:ID="sCenter"><Alignment ss:Horizontal="Center" ss:Vertical="Center"/></Style>
    <Style ss:ID="sNum"><NumberFormat ss:Format="#,##0"/><Alignment ss:Horizontal="Right" ss:Vertical="Center"/></Style>
    <Style ss:ID="sNumIn"><Font ss:FontName="Calibri" ss:Size="10" ss:Color="#0B4DA2"/><NumberFormat ss:Format="#,##0"/><Alignment ss:Horizontal="Right" ss:Vertical="Center"/></Style>
    <Style ss:ID="sVnd"><NumberFormat ss:Format="#,##0&quot; ₫&quot;"/><Alignment ss:Horizontal="Right" ss:Vertical="Center"/></Style>
    <Style ss:ID="sVndIn"><Font ss:FontName="Calibri" ss:Size="10" ss:Color="#0B4DA2"/><NumberFormat ss:Format="#,##0&quot; ₫&quot;"/><Alignment ss:Horizontal="Right" ss:Vertical="Center"/></Style>
    <Style ss:ID="sVndBold"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#0F1E3A"/><NumberFormat ss:Format="#,##0&quot; ₫&quot;"/><Alignment ss:Horizontal="Right" ss:Vertical="Center"/></Style>
    <Style ss:ID="sPct"><NumberFormat ss:Format="0.0%"/><Alignment ss:Horizontal="Right" ss:Vertical="Center"/></Style>
    <Style ss:ID="sRoas"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#0F1E3A"/><NumberFormat ss:Format="0.00&quot;x&quot;"/><Alignment ss:Horizontal="Right" ss:Vertical="Center"/></Style>
    <Style ss:ID="sDays"><NumberFormat ss:Format="0.0&quot; ngày&quot;"/><Alignment ss:Horizontal="Right" ss:Vertical="Center"/></Style>
    <Style ss:ID="sDate"><Font ss:FontName="Calibri" ss:Size="10" ss:Color="#0B4DA2"/><NumberFormat ss:Format="dd/mm/yyyy"/><Alignment ss:Horizontal="Center" ss:Vertical="Center"/></Style>
    <Style ss:ID="sTotText"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#0F1E3A"/><Interior ss:Color="#E8EEF7" ss:Pattern="Solid"/></Style>
    <Style ss:ID="sTotNum"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#0F1E3A"/><Interior ss:Color="#E8EEF7" ss:Pattern="Solid"/><NumberFormat ss:Format="#,##0"/></Style>
    <Style ss:ID="sTotVnd"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#0F1E3A"/><Interior ss:Color="#E8EEF7" ss:Pattern="Solid"/><NumberFormat ss:Format="#,##0&quot; ₫&quot;"/></Style>
    <Style ss:ID="sTotPct"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#0F1E3A"/><Interior ss:Color="#E8EEF7" ss:Pattern="Solid"/><NumberFormat ss:Format="0.0%"/></Style>
    <Style ss:ID="sTotRoas"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#0F1E3A"/><Interior ss:Color="#E8EEF7" ss:Pattern="Solid"/><NumberFormat ss:Format="0.00&quot;x&quot;"/></Style>
    <Style ss:ID="sTotDays"><Font ss:FontName="Calibri" ss:Size="10" ss:Bold="1" ss:Color="#0F1E3A"/><Interior ss:Color="#E8EEF7" ss:Pattern="Solid"/><NumberFormat ss:Format="0.0&quot; ngày&quot;"/></Style>
  </Styles>"""

    s = model["summary"]
    kpi_map: Dict[int, List[Tuple[Any, str, Optional[str]]]] = {}
    for i, r in enumerate(s["kpi_rows"]):
        kpi_map[6 + i] = r
    for i, r in enumerate(s["channel_rows"]):
        kpi_map[s["ch_start"] + i] = r
    kpi_map[s["ch_tot"]] = s["channel_total_row"]
    for i, r in enumerate(s["status_rows"]):
        kpi_map[s["st_start"] + i] = r
    kpi_map[s["st_tot"]] = s["status_total_row"]

    ws_kpi_xml = _build_spreadsheetml_sheet(
        name="Tong_Quan_KPI",
        title=f"TỔNG QUAN KPI TÀI CHÍNH, TỒN KHO & SẢN XUẤT VIDEO — {meta['brand'].upper()}",
        subtitle=sub,
        max_col=8,
        freeze_row=5,
        rows_map=kpi_map,
        section_rows={
            4: "1. CHỈ SỐ ĐIỀU HÀNH CHÍNH (EXECUTIVE KPI SUMMARY)",
            s["ch_section_row"]: "2. PHÂN BỔ NGÂN SÁCH & HIỆU SUẤT ROAS THEO KÊNH QUẢNG CÁO",
            s["st_section_row"]: "3. PHÂN BỔ TIẾN ĐỘ SẢN XUẤT & KIỂM DUYỆT VIDEO THEO TRẠNG THÁI",
        },
        header_rows={
            5: ["STT", "Nhóm Chỉ Số", "Chỉ Số KPI", "Giá Trị Hiện Tại", "Đơn Vị", "Nguồn", "Đánh Giá", "Ghi Chú"],
            s["ch_header_row"]: ["Kênh Quảng Cáo", "Số CD", "Ngân Sách KH", "Chi Phí Thực Tế", "Số Đơn", "Doanh Thu", "ROAS", "Tỷ Trọng DT"],
            s["st_header_row"]: ["Trạng Thái Video", "Số Lượng", "Tỷ Trọng", "Chi Phí SX", "Thời Lượng (s)", "Số Cuts", "Chi Phí TB", "Khuyến Nghị"],
        },
        col_widths=[22, 20, 34, 21, 14, 21, 22, 34],
    )

    def _detail_xml(sheet_name: str, title: str, block: Dict[str, Any], widths: List[float]) -> str:
        rmap: Dict[int, List[Tuple[Any, str, Optional[str]]]] = {}
        for i, r in enumerate(block["rows"]):
            rmap[block["start"] + i] = r
        rmap[block["tot"]] = block["total_row"]
        return _build_spreadsheetml_sheet(
            name=sheet_name,
            title=title,
            subtitle=sub,
            max_col=len(block["headers"]),
            freeze_row=4,
            rows_map=rmap,
            section_rows={},
            header_rows={4: block["headers"]},
            col_widths=widths,
        )

    ws_ads_xml = _detail_xml(
        "Ngan_Sach_Ads_ROAS",
        f"KẾ HOẠCH NGÂN SÁCH ADS & HIỆU SUẤT ROAS — {meta['brand'].upper()}",
        model["ads"],
        [11, 20, 36, 18, 18, 13, 19, 19, 13, 16, 19, 12, 14, 18],
    )
    ws_sku_xml = _detail_xml(
        "Ton_Kho_SKU",
        f"QUẢN LÝ TỒN KHO SKU & DỰ BÁO NHẬP HÀNG — {meta['brand'].upper()}",
        model["sku"],
        [13, 36, 20, 18, 18, 15, 14, 15, 20, 16, 17, 16, 20],
    )
    ws_vid_xml = _detail_xml(
        "Lich_San_Xuat_Video",
        f"LỊCH SẢN XUẤT VIDEO & NGHIỆM THU QC — {meta['brand'].upper()}",
        model["video"],
        [11, 44, 13, 19, 18, 15, 13, 13, 16, 18, 17, 22, 34],
    )

    full_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<?mso-application progid="Excel.Sheet"?>\n'
        '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"\n'
        ' xmlns:o="urn:schemas-microsoft-com:office:office"\n'
        ' xmlns:x="urn:schemas-microsoft-com:office:excel"\n'
        ' xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">\n'
        f"{styles_xml}\n"
        f"{ws_kpi_xml}\n"
        f"{ws_ads_xml}\n"
        f"{ws_sku_xml}\n"
        f"{ws_vid_xml}\n"
        "</Workbook>\n"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(full_xml, encoding="utf-8")
    return out_path


# =============================================================================
# 6. ĐIỀU PHỐI XUẤT & SELF-TEST NGHIÊM NGẶT
# =============================================================================


def generate_studio_sheet(
    input_json: Optional[str],
    out_xlsx: str,
    engine: str = "auto",
) -> Tuple[Path, str]:
    raw_data: Optional[Dict[str, Any]] = None
    if input_json:
        raw_data = json.loads(Path(input_json).read_text(encoding="utf-8"))
    model = build_workbook_model(raw_data)
    out_path = Path(out_xlsx).resolve()

    if engine == "openpyxl":
        if not HAS_OPENPYXL:
            raise RuntimeError("Thư viện openpyxl chưa được cài đặt.")
        return _export_openpyxl(model, out_path), "openpyxl"
    if engine == "spreadsheetml":
        return _export_spreadsheetml(model, out_path), "spreadsheetml"

    # Auto mode: ưu tiên openpyxl, fallback SpreadsheetML XML hợp lệ
    if HAS_OPENPYXL:
        return _export_openpyxl(model, out_path), "openpyxl"
    return _export_spreadsheetml(model, out_path), "spreadsheetml"


def run_self_test() -> None:
    """Kiểm thử toàn diện cả nhánh openpyxl (.xlsx) lẫn nhánh fallback SpreadsheetML XML."""
    with tempfile.TemporaryDirectory(prefix="studio_kpi_v7_") as tmpdir:
        tmp = Path(tmpdir)
        in_json = tmp / "sample_studio_input.json"
        in_json.write_text(json.dumps(DEFAULT_STUDIO_DATA, ensure_ascii=False, indent=2), encoding="utf-8")

        # 1. Kiểm thử Fallback SpreadsheetML XML (luôn kiểm tra độc lập)
        xml_out = tmp / "fallback_spreadsheetml.xml"
        p_xml, eng_xml = generate_studio_sheet(str(in_json), str(xml_out), engine="spreadsheetml")
        assert eng_xml == "spreadsheetml" and p_xml.exists() and p_xml.stat().st_size > 4000
        tree = ET.parse(str(p_xml))
        root = tree.getroot()
        ns = {"ss": "urn:schemas-microsoft-com:office:spreadsheet"}
        sheets_xml = root.findall("ss:Worksheet", ns)
        assert len(sheets_xml) == 4, f"Expected 4 XML sheets, got {len(sheets_xml)}"
        xml_text = p_xml.read_text(encoding="utf-8")
        for token in ("=SUM(", "=IFERROR(", "=COUNTIF(", "FreezePanes"):
            assert token in xml_text, f"Missing {token} in SpreadsheetML fallback"

        # 2. Kiểm thử nhánh openpyxl nếu có sẵn (môi trường Python 3.11 hiện tại có openpyxl)
        if HAS_OPENPYXL:
            xlsx_out = tmp / "studio_kpi_financial_v7.xlsx"
            p_xlsx, eng_xlsx = generate_studio_sheet(str(in_json), str(xlsx_out), engine="openpyxl")
            assert eng_xlsx == "openpyxl" and p_xlsx.exists() and p_xlsx.stat().st_size > 8000

            wb = openpyxl.load_workbook(str(p_xlsx), data_only=False)
            expected_sheets = ["Tong_Quan_KPI", "Ngan_Sach_Ads_ROAS", "Ton_Kho_SKU", "Lich_San_Xuat_Video"]
            assert wb.sheetnames == expected_sheets, f"Unexpected sheets: {wb.sheetnames}"

            formulas_found: List[str] = []
            vnd_cells = 0
            for name in expected_sheets:
                ws = wb[name]
                assert ws.freeze_panes is not None, f"Sheet {name} missing freeze_panes"
                for row in ws.iter_rows():
                    for cell in row:
                        if isinstance(cell.value, str) and cell.value.startswith("="):
                            formulas_found.append(cell.value)
                        if cell.number_format and "₫" in str(cell.number_format):
                            vnd_cells += 1

            joined = "\n".join(formulas_found)
            assert "=SUM(" in joined, "Missing =SUM(...) dynamic formula"
            assert "=IFERROR(" in joined, "Missing =IFERROR(...) dynamic formula"
            assert "=COUNTIF(" in joined, "Missing =COUNTIF(...) dynamic formula"
            assert "=SUMIF(" in joined, "Missing =SUMIF(...) dynamic formula"
            assert len(formulas_found) >= 80, f"Too few dynamic formulas: {len(formulas_found)}"
            assert vnd_cells >= 40, f"Too few VND currency formatted cells: {vnd_cells}"
            assert len(wb["Tong_Quan_KPI"]._charts) >= 1, "Missing chart on Tong_Quan_KPI"
            wb.close()
            print(
                f"[V7 XLSX Check] sheets=4 | formulas={len(formulas_found)} | vnd_cells={vnd_cells} "
                f"| openpyxl_bytes={p_xlsx.stat().st_size} | fallback_xml_bytes={p_xml.stat().st_size}"
            )
        else:
            print(f"[V7 SpreadsheetML Fallback Check] sheets=4 | fallback_xml_bytes={p_xml.stat().st_size}")

    print("SELF_TEST_OK")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Xuất bảng tính Kế hoạch Ngân sách Ads, ROAS, Tồn kho SKU & Lịch sản xuất Video chuẩn V7."
    )
    parser.add_argument("--input-json", default="", help="Đường dẫn file JSON dữ liệu đầu vào (tùy chọn).")
    parser.add_argument("--out-xlsx", default="", help="Đường dẫn file .xlsx (hoặc .xml) xuất ra.")
    parser.add_argument(
        "--engine",
        choices=["auto", "openpyxl", "spreadsheetml"],
        default="auto",
        help="Chọn engine xuất bảng tính (mặc định: auto = openpyxl -> fallback spreadsheetml).",
    )
    parser.add_argument("--self-test", action="store_true", help="Chạy kiểm thử tự động toàn bộ tính năng.")
    args = parser.parse_args()

    if args.self_test:
        run_self_test()
        return 0

    if not args.out_xlsx:
        parser.error("Cần truyền --out-xlsx <đường_dẫn_xuất> hoặc dùng --self-test.")

    out_path, used_engine = generate_studio_sheet(args.input_json or None, args.out_xlsx, engine=args.engine)
    print(f"[StudioKPI-V7] Exported ({used_engine}) -> {out_path} ({out_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
