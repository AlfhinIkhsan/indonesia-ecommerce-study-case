"""FastAPI backend for the Indonesia E-Commerce Study Case React dashboard."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from src.analysis import calculate_kpis, category_counts, filter_data, generate_insights
from src.cleaning import QualityReport, clean_sales_data
from src.data_loader import load_workbook

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT_DIR / "data" / "Indonesia_ECommerce_Study_Case.xlsx"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
PREVIEW_COLUMNS = [
    "ID Pesanan",
    "Tanggal Pesanan",
    "Provinsi",
    "Kota/Kabupaten",
    "Kategori Produk",
    "Status Pesanan",
    "Metode Pembayaran",
    "Jumlah Item",
    "Jumlah Retur",
    "Total Pembayaran (IDR)",
]


@dataclass(frozen=True)
class AppData:
    """Read-only container for cleaned dataset and quality report."""

    clean: pd.DataFrame
    quality: QualityReport
    source_name: str


def _load_default_data() -> AppData:
    raw = load_workbook(DEFAULT_DATA)
    clean, quality = clean_sales_data(raw)
    if clean.empty:
        raise ValueError("Tidak ada pesanan valid setelah pembersihan.")
    return AppData(clean=clean, quality=quality, source_name=DEFAULT_DATA.name)


try:
    _data: AppData | None = _load_default_data()
except Exception:
    logger.warning("Dataset default tidak dapat dimuat (%s).", DEFAULT_DATA, exc_info=True)
    _data = None

app = FastAPI(
    title="Indonesia E-Commerce Study Case API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _require_data() -> AppData:
    if _data is None:
        raise HTTPException(
            status_code=503,
            detail="Data tidak tersedia. Pastikan file dataset ada di folder data/.",
        )
    return _data


def _apply_filters(
    data: AppData,
    start_date: str | None,
    end_date: str | None,
    provinces: list[str] | None,
    categories: list[str] | None,
    payment_methods: list[str] | None,
) -> pd.DataFrame:
    try:
        if start_date and end_date:
            start = pd.Timestamp(start_date)
            end = pd.Timestamp(end_date)
            if start > end:
                raise HTTPException(
                    status_code=400,
                    detail="Tanggal mulai tidak boleh lebih besar dari tanggal akhir.",
                )
        return filter_data(
            data.clean,
            start_date or None,
            end_date or None,
            provinces or None,
            categories or None,
            payment_methods or None,
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=f"Parameter filter tidak valid: {exc}") from exc


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "data_loaded": _data is not None}


@app.get("/api/metadata")
def get_metadata() -> dict[str, Any]:
    data = _require_data()
    clean = data.clean
    categories = sorted(
        [
            item
            for item in clean["Kategori Produk"]
            .dropna()
            .str.split(",")
            .explode()
            .str.strip()
            .unique()
            .tolist()
            if item
        ]
    )
    return {
        "source_name": data.source_name,
        "min_date": clean["Tanggal Pesanan"].min().strftime("%Y-%m-%d"),
        "max_date": clean["Tanggal Pesanan"].max().strftime("%Y-%m-%d"),
        "provinces": sorted(clean["Provinsi"].dropna().unique().tolist()),
        "categories": categories,
        "payment_methods": sorted(clean["Metode Pembayaran"].dropna().unique().tolist()),
        "quality": asdict(data.quality),
    }


@app.get("/api/dashboard")
def get_dashboard(
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    provinces: list[str] | None = Query(default=None),
    categories: list[str] | None = Query(default=None),
    payment_methods: list[str] | None = Query(default=None),
) -> dict[str, Any]:
    data = _require_data()
    filtered = _apply_filters(data, start_date, end_date, provinces, categories, payment_methods)
    kpis = calculate_kpis(filtered)

    if filtered.empty:
        return {
            "kpis": kpis,
            "monthly_trend": [],
            "top_provinces": [],
            "top_categories": [],
            "payment_methods": [],
            "order_statuses": [],
            "insights": "Tidak terdapat pesanan pada kriteria yang dipilih.",
            "preview": [],
            "filtered_count": 0,
            "quality": asdict(data.quality),
        }

    trend = (
        filtered.groupby("Bulan")
        .agg(
            pembayaran=("Total Pembayaran (IDR)", "sum"),
            pesanan=("ID Pesanan", "nunique"),
        )
        .reset_index()
        .sort_values("Bulan")
    )
    all_months = pd.period_range(trend["Bulan"].min(), trend["Bulan"].max(), freq="M")
    trend = (
        trend.set_index("Bulan")
        .reindex(all_months.astype(str))
        .rename_axis("Bulan")
        .reset_index()
    )
    monthly_trend = [
        {
            "bulan": row["Bulan"],
            "pembayaran": None if pd.isna(row["pembayaran"]) else float(row["pembayaran"]),
            "pesanan": None if pd.isna(row["pesanan"]) else int(row["pesanan"]),
        }
        for _, row in trend.iterrows()
    ]

    prov_df = (
        filtered.groupby("Provinsi", as_index=False)["Total Pembayaran (IDR)"]
        .sum()
        .sort_values("Total Pembayaran (IDR)", ascending=False)
        .head(10)
    )
    top_provinces = [
        {"provinsi": row["Provinsi"], "total": float(row["Total Pembayaran (IDR)"])}
        for _, row in prov_df.iterrows()
    ]

    cat_series = category_counts(filtered).head(10)
    top_categories = [
        {"kategori": str(idx), "pesanan": int(val)} for idx, val in cat_series.items()
    ]

    pay_df = (
        filtered.groupby("Metode Pembayaran", as_index=False)["Total Pembayaran (IDR)"]
        .sum()
        .sort_values("Total Pembayaran (IDR)", ascending=False)
    )
    if len(pay_df) > 6:
        others = float(pay_df.iloc[5:]["Total Pembayaran (IDR)"].sum())
        pay_df = pay_df.head(5).copy().reset_index(drop=True)
        pay_df.loc[len(pay_df)] = ["Lainnya", others]
    payment_dist = [
        {"metode": row["Metode Pembayaran"], "total": float(row["Total Pembayaran (IDR)"])}
        for _, row in pay_df.iterrows()
    ]

    status_series = (
        filtered.groupby("Status Pesanan")["ID Pesanan"]
        .nunique()
        .sort_values(ascending=False)
    )
    status_dist = [
        {"status": str(idx), "pesanan": int(val)} for idx, val in status_series.items()
    ]

    preview_df = (
        filtered.sort_values("Tanggal Pesanan", ascending=False)
        .head(200)[PREVIEW_COLUMNS]
        .copy()
    )
    preview_df["Tanggal Pesanan"] = preview_df["Tanggal Pesanan"].dt.strftime("%Y-%m-%d")
    preview = preview_df.astype(object).where(pd.notna(preview_df), None).to_dict(orient="records")

    return {
        "kpis": kpis,
        "monthly_trend": monthly_trend,
        "top_provinces": top_provinces,
        "top_categories": top_categories,
        "payment_methods": payment_dist,
        "order_statuses": status_dist,
        "insights": generate_insights(filtered),
        "preview": preview,
        "filtered_count": len(filtered),
        "quality": asdict(data.quality),
    }


@app.get("/api/export")
def export_filtered_excel(
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    provinces: list[str] | None = Query(default=None),
    categories: list[str] | None = Query(default=None),
    payment_methods: list[str] | None = Query(default=None),
) -> StreamingResponse:
    data = _require_data()
    filtered = _apply_filters(data, start_date, end_date, provinces, categories, payment_methods)
    if filtered.empty:
        raise HTTPException(status_code=404, detail="Tidak ada data untuk diekspor.")

    kpis = calculate_kpis(filtered)
    summary = pd.DataFrame(
        [
            ("Total pembayaran (IDR)", kpis["payment_total"]),
            ("Pesanan tercatat", kpis["total_orders"]),
            ("Pesanan selesai", kpis["completed_orders"]),
            ("Rata-rata pembayaran (IDR)", kpis["average_payment"]),
            ("Unit dipesan", kpis["units_ordered"]),
            ("Unit retur", kpis["returned_units"]),
            ("Rasio pembatalan", kpis["cancellation_rate"]),
        ],
        columns=["Indikator", "Nilai"],
    )

    export_cols = [col for col in filtered.columns if col not in {"Bulan Mulai", "Bulan"}]
    export_frame = filtered[export_cols].copy()
    if "Tanggal Pesanan" in export_frame.columns:
        export_frame["Tanggal Pesanan"] = export_frame["Tanggal Pesanan"].dt.strftime("%Y-%m-%d")

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Ringkasan", index=False)
        export_frame.to_excel(writer, sheet_name="Pesanan", index=False)
        writer.sheets["Ringkasan"].freeze_panes = "A2"
        order_sheet = writer.sheets["Pesanan"]
        order_sheet.freeze_panes = "A2"
        order_sheet.auto_filter.ref = order_sheet.dimensions
    buffer.seek(0)

    disposition = 'attachment; filename="hasil_filter_ecommerce.xlsx"'
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": disposition},
    )


@app.get("/api/download-source")
def download_source() -> FileResponse:
    if not DEFAULT_DATA.exists():
        raise HTTPException(status_code=404, detail="File dataset sumber tidak ditemukan.")
    return FileResponse(
        path=DEFAULT_DATA,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=DEFAULT_DATA.name,
    )


if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
