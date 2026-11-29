"""FastAPI backend for the Indonesia E-Commerce Study Case React dashboard."""

from __future__ import annotations

import logging
import os
from dataclasses import asdict, dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT_DIR / "data" / "Indonesia_ECommerce_Study_Case.xlsx"
DEFAULT_CACHE = ROOT_DIR / "data" / "cleaned_sales.csv.gz"
DEFAULT_QUALITY = ROOT_DIR / "data" / "cleaned_sales_quality.json"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
PREVIEW_LIMIT = 200
MAX_FILTER_VALUES = 50
MAX_FILTER_VALUE_LENGTH = 100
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

    clean: Any
    quality: Any
    source_name: str


def _load_default_data() -> AppData:
    from src.data_loader import load_clean_cache

    clean, quality = load_clean_cache(DEFAULT_CACHE, DEFAULT_QUALITY)
    if clean.empty:
        raise ValueError("Tidak ada pesanan valid setelah pembersihan.")
    return AppData(clean=clean, quality=quality, source_name=DEFAULT_DATA.name)


_data: AppData | None = None
_data_lock = Lock()
app = FastAPI(
    title="Indonesia E-Commerce Study Case API",
    version="1.0.0",
)

default_origins = [
    "https://indonesia-ecommerce-study-case.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]
allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", ",".join(default_origins)).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "HEAD", "OPTIONS"],
    allow_headers=["Accept", "Content-Type"],
)


@app.middleware("http")
async def add_security_and_cache_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.method in {"GET", "HEAD"} and request.url.path in {
        "/api/metadata",
        "/api/dashboard",
        "/api/download-source",
    }:
        response.headers["Cache-Control"] = "public, s-maxage=300, stale-while-revalidate=600"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_query_parameters(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    logger.info("Invalid query parameters for %s: %s", request.url.path, exc.errors())
    return JSONResponse(
        status_code=400,
        content={"detail": "Parameter API tidak valid atau melewati batas yang diizinkan."},
    )


def _require_data() -> AppData:
    global _data
    if _data is None:
        with _data_lock:
            if _data is None:
                try:
                    _data = _load_default_data()
                except (FileNotFoundError, ImportError, OSError, ValueError) as exc:
                    logger.exception("Dataset default tidak dapat dimuat (%s).", DEFAULT_DATA)
                    raise HTTPException(
                        status_code=503,
                        detail="Data tidak tersedia. Pastikan cache dataset tersedia.",
                    ) from exc
    return _data


def _apply_filters(
    data: AppData,
    start_date: str | None,
    end_date: str | None,
    provinces: list[str] | None,
    categories: list[str] | None,
    payment_methods: list[str] | None,
) -> Any:
    import pandas as pd

    from src.analysis import filter_data

    try:
        if (start_date and len(start_date) > 10) or (end_date and len(end_date) > 10):
            raise HTTPException(status_code=400, detail="Tanggal filter tidak valid.")
        filter_values = [provinces or [], categories or [], payment_methods or []]
        if any(len(values) > MAX_FILTER_VALUES for values in filter_values):
            raise HTTPException(
                status_code=400,
                detail=f"Maksimal {MAX_FILTER_VALUES} nilai untuk setiap filter.",
            )
        if any(
            len(value) > MAX_FILTER_VALUE_LENGTH
            for values in filter_values
            for value in values
        ):
            raise HTTPException(
                status_code=400,
                detail=f"Panjang nilai filter maksimal {MAX_FILTER_VALUE_LENGTH} karakter.",
            )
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
    _require_data()
    return {"status": "ok", "data_loaded": True}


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
    start_date: str | None = Query(default=None, max_length=10),
    end_date: str | None = Query(default=None, max_length=10),
    provinces: list[str] | None = Query(default=None, max_length=MAX_FILTER_VALUES),
    categories: list[str] | None = Query(default=None, max_length=MAX_FILTER_VALUES),
    payment_methods: list[str] | None = Query(default=None, max_length=MAX_FILTER_VALUES),
) -> dict[str, Any]:
    import pandas as pd

    from src.analysis import calculate_kpis, category_counts, generate_insights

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
            "preview_limit": PREVIEW_LIMIT,
            "missing_months": [],
            "others_breakdown": [],
            "filtered_count": 0,
            "quality": {
                **asdict(data.quality),
                "zero_payment_orders": 0,
                "missing_item_rows": 0,
            },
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
    missing_months = [
        month["bulan"] for month in monthly_trend if month["pembayaran"] is None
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
    others_breakdown: list[dict[str, Any]] = []
    if len(pay_df) > 6:
        other_rows = pay_df.iloc[5:]
        others = float(other_rows["Total Pembayaran (IDR)"].sum())
        others_breakdown = [
            {"metode": str(row["Metode Pembayaran"]), "total": float(row["Total Pembayaran (IDR)"])}
            for _, row in other_rows.iterrows()
        ]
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
        .head(PREVIEW_LIMIT)[PREVIEW_COLUMNS]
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
        "preview_limit": PREVIEW_LIMIT,
        "missing_months": missing_months,
        "others_breakdown": others_breakdown,
        "filtered_count": len(filtered),
        "quality": {
            **asdict(data.quality),
            "zero_payment_orders": int(
                filtered.loc[
                    filtered["Total Pembayaran (IDR)"].eq(0), "ID Pesanan"
                ].nunique()
            ),
            "missing_item_rows": int(filtered["Jumlah Item"].isna().sum()),
        },
    }


def _build_excel_bytes(filtered: Any) -> bytes:
    import pandas as pd

    from src.analysis import calculate_kpis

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
    return buffer.getvalue()


@lru_cache(maxsize=1)
def _default_excel_bytes() -> bytes:
    return _build_excel_bytes(_require_data().clean)


@app.get("/api/export")
def export_filtered_excel(
    start_date: str | None = Query(default=None, max_length=10),
    end_date: str | None = Query(default=None, max_length=10),
    provinces: list[str] | None = Query(default=None, max_length=MAX_FILTER_VALUES),
    categories: list[str] | None = Query(default=None, max_length=MAX_FILTER_VALUES),
    payment_methods: list[str] | None = Query(default=None, max_length=MAX_FILTER_VALUES),
) -> StreamingResponse:
    data = _require_data()
    filtered = _apply_filters(data, start_date, end_date, provinces, categories, payment_methods)
    if filtered.empty:
        raise HTTPException(status_code=404, detail="Tidak ada data untuk diekspor.")

    min_date = data.clean["Tanggal Pesanan"].min().strftime("%Y-%m-%d")
    max_date = data.clean["Tanggal Pesanan"].max().strftime("%Y-%m-%d")
    is_default = (
        not provinces
        and not categories
        and not payment_methods
        and start_date in (None, min_date)
        and end_date in (None, max_date)
    )
    buffer = BytesIO(
        _default_excel_bytes() if is_default else _build_excel_bytes(filtered)
    )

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
