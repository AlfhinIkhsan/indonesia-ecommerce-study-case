import pandas as pd


def calculate_kpis(frame: pd.DataFrame) -> dict[str, float | int]:
    total_orders = int(frame["ID Pesanan"].nunique())
    payment_total = float(frame["Total Pembayaran (IDR)"].sum())
    paid_orders = int(
        frame.loc[frame["Total Pembayaran (IDR)"] > 0, "ID Pesanan"].nunique()
    )
    cancelled_orders = int(frame.loc[frame["Status Pesanan"] == "Dibatalkan", "ID Pesanan"].nunique())
    return {
        "payment_total": payment_total,
        "total_orders": total_orders,
        "completed_orders": int(frame.loc[frame["Status Pesanan"] == "Selesai", "ID Pesanan"].nunique()),
        "cancellation_rate": cancelled_orders / total_orders if total_orders else 0.0,
        "units_ordered": float(frame["Jumlah Item"].sum()),
        "returned_units": int(frame["Jumlah Retur"].sum()),
        "average_payment": payment_total / paid_orders if paid_orders else 0.0,
    }


def filter_data(
    frame: pd.DataFrame,
    start_date,
    end_date,
    provinces,
    categories,
    payment_methods,
) -> pd.DataFrame:
    filtered = frame.copy()
    if start_date:
        filtered = filtered.loc[filtered["Tanggal Pesanan"] >= pd.Timestamp(start_date).normalize()]
    if end_date:
        filtered = filtered.loc[filtered["Tanggal Pesanan"] <= pd.Timestamp(end_date).normalize()]
    if provinces:
        filtered = filtered.loc[filtered["Provinsi"].isin(provinces)]
    if categories:
        filtered = filtered.loc[filtered["Kategori Produk"].isin(categories)]
    if payment_methods:
        filtered = filtered.loc[filtered["Metode Pembayaran"].isin(payment_methods)]
    return filtered


def aggregate(frame: pd.DataFrame, dimension: str, value_column: str) -> pd.DataFrame:
    return (
        frame.groupby(dimension, as_index=False)[value_column]
        .sum()
        .sort_values(value_column, ascending=False)
    )
