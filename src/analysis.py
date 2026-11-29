"""Business analysis functions for Indonesia e-commerce study case."""

from __future__ import annotations

import re
from datetime import datetime

import pandas as pd


def category_counts(frame: pd.DataFrame) -> pd.Series:
    """Count unique orders per product category.

    Handles comma-separated multi-category values by splitting, stripping,
    and counting each non-empty category independently.
    """
    categories = frame[["ID Pesanan", "Kategori Produk"]].copy()
    categories["Kategori Produk"] = (
        categories["Kategori Produk"].fillna("").astype(str).str.split(",")
    )
    categories = categories.explode("Kategori Produk")
    categories["Kategori Produk"] = categories["Kategori Produk"].str.strip()
    categories = categories.loc[categories["Kategori Produk"].ne("")]
    return (
        categories.groupby("Kategori Produk")["ID Pesanan"]
        .nunique()
        .sort_values(ascending=False)
    )


def calculate_kpis(frame: pd.DataFrame) -> dict[str, float | int]:
    """Calculate key performance indicators from cleaned order data."""
    total_orders = int(frame["ID Pesanan"].nunique())
    payment_total = float(frame["Total Pembayaran (IDR)"].sum())
    paid_orders = int(
        frame.loc[frame["Total Pembayaran (IDR)"] > 0, "ID Pesanan"].nunique()
    )
    cancelled_orders = int(
        frame.loc[frame["Status Pesanan"] == "Dibatalkan", "ID Pesanan"].nunique()
    )
    return {
        "payment_total": payment_total,
        "total_orders": total_orders,
        "paid_orders": paid_orders,
        "completed_orders": int(
            frame.loc[frame["Status Pesanan"] == "Selesai", "ID Pesanan"].nunique()
        ),
        "cancellation_rate": cancelled_orders / total_orders if total_orders else 0.0,
        "units_ordered": float(frame["Jumlah Item"].sum()),
        "returned_units": int(frame["Jumlah Retur"].sum()),
        "average_payment": payment_total / paid_orders if paid_orders else 0.0,
    }


def format_number_id(value: int | float) -> str:
    """Format a number with Indonesian thousands separators."""
    number = int(round(value))
    digits = str(abs(number))
    groups = []
    while digits:
        groups.append(digits[-3:])
        digits = digits[:-3]
    formatted = ".".join(reversed(groups)) or "0"
    return f"-{formatted}" if number < 0 else formatted


def format_idr(value: float) -> str:
    """Format a numeric amount as Indonesian Rupiah."""
    return f"Rp {format_number_id(value)}"


def generate_insights(frame: pd.DataFrame) -> str:
    """Generate a short descriptive-insight paragraph for *frame*."""
    if frame.empty:
        return "Tidak terdapat pesanan pada kriteria yang dipilih."

    province_sums = frame.groupby("Provinsi")["Total Pembayaran (IDR)"].sum()
    top_province = str(province_sums.idxmax())
    province_value = float(province_sums.max())

    cat_counts = category_counts(frame)
    if cat_counts.empty:
        cat_sentence = "Kategori produk belum terisi pada data terpilih."
    else:
        top_category = str(cat_counts.idxmax())
        category_orders = int(cat_counts.max())
        cat_sentence = (
            f"Kategori yang paling sering tercantum pada pesanan adalah **{top_category}** "
            f"({format_number_id(category_orders)} pesanan; satu pesanan dapat memuat "
            "lebih dari satu kategori)."
        )

    top_method = str(frame.groupby("Metode Pembayaran")["ID Pesanan"].nunique().idxmax())
    kpis = calculate_kpis(frame)
    cancellation_rate = f"{kpis['cancellation_rate']:.2%}".replace(".", ",")

    return (
        f"Provinsi dengan total pembayaran terbesar adalah **{top_province}** "
        f"(**{format_idr(province_value)}**). {cat_sentence} Metode pembayaran "
        f"yang paling banyak digunakan adalah **{top_method}**. Rasio pesanan "
        f"berstatus dibatalkan pada data terpilih adalah **{cancellation_rate}**. "
        "Temuan ini bersifat deskriptif dan dataset bersifat sintetis untuk latihan."
    )


def _normalize_date_bound(value: datetime | str) -> pd.Timestamp:
    ts = pd.Timestamp(value)
    if ts.tzinfo is not None:
        ts = ts.tz_convert(None)
    return ts.normalize()


def filter_data(
    frame: pd.DataFrame,
    start_date: datetime | str | None,
    end_date: datetime | str | None,
    provinces: list[str] | None = None,
    categories: list[str] | None = None,
    payment_methods: list[str] | None = None,
) -> pd.DataFrame:
    """Filter order data by date range, provinces, categories, and payment methods.

    Categories match whole comma-separated tokens so partial names (e.g.
    ``"Mangkok"`` vs ``"Mangkok Sambal / Saus"``) do not cause false positives.
    """
    filtered = frame.copy()
    if start_date:
        filtered = filtered.loc[
            filtered["Tanggal Pesanan"] >= _normalize_date_bound(start_date)
        ]
    if end_date:
        filtered = filtered.loc[
            filtered["Tanggal Pesanan"] <= _normalize_date_bound(end_date)
        ]
    if provinces:
        filtered = filtered.loc[filtered["Provinsi"].isin(provinces)]
    if categories:
        clean_cats = [cat.strip() for cat in categories if cat and cat.strip()]
        if clean_cats:
            joined = "|".join(re.escape(cat) for cat in clean_cats)
            pattern = rf"(?:^|,)\s*(?:{joined})\s*(?:,|$)"
            filtered = filtered.loc[
                filtered["Kategori Produk"].str.contains(pattern, case=False, na=False, regex=True)
            ]
    if payment_methods:
        filtered = filtered.loc[filtered["Metode Pembayaran"].isin(payment_methods)]
    return filtered
