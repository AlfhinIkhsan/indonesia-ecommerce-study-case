"""Business analysis functions for Indonesia e-commerce study case."""

from __future__ import annotations

import re
from datetime import datetime

import pandas as pd


def category_counts(frame: pd.DataFrame) -> pd.Series:
    """Count unique orders per product category.

    Handles comma-separated multi-category values by splitting, stripping,
    and counting each category independently.
    """
    categories = frame[["ID Pesanan", "Kategori Produk"]].copy()
    categories["Kategori Produk"] = categories["Kategori Produk"].str.split(",")
    categories = categories.explode("Kategori Produk")
    categories["Kategori Produk"] = categories["Kategori Produk"].str.strip()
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
        "completed_orders": int(
            frame.loc[frame["Status Pesanan"] == "Selesai", "ID Pesanan"].nunique()
        ),
        "cancellation_rate": cancelled_orders / total_orders if total_orders else 0.0,
        "units_ordered": float(frame["Jumlah Item"].sum()),
        "returned_units": int(frame["Jumlah Retur"].sum()),
        "average_payment": payment_total / paid_orders if paid_orders else 0.0,
    }


def filter_data(
    frame: pd.DataFrame,
    start_date: datetime | str | None,
    end_date: datetime | str | None,
    provinces: list[str] | None = None,
    categories: list[str] | None = None,
    payment_methods: list[str] | None = None,
) -> pd.DataFrame:
    """Filter order data by date range, provinces, categories, and payment methods.

    Categories use substring matching via regex so that rows with
    comma-separated multi-category values (e.g. ``"Elektronik, Pakaian"``)
    are matched when any individual category is selected.
    """
    filtered = frame.copy()
    if start_date:
        filtered = filtered.loc[
            filtered["Tanggal Pesanan"] >= pd.Timestamp(start_date).normalize()
        ]
    if end_date:
        filtered = filtered.loc[
            filtered["Tanggal Pesanan"] <= pd.Timestamp(end_date).normalize()
        ]
    if provinces:
        filtered = filtered.loc[filtered["Provinsi"].isin(provinces)]
    if categories:
        pattern = "|".join(re.escape(cat) for cat in categories)
        filtered = filtered.loc[
            filtered["Kategori Produk"].str.contains(pattern, case=False, na=False)
        ]
    if payment_methods:
        filtered = filtered.loc[filtered["Metode Pembayaran"].isin(payment_methods)]
    return filtered
