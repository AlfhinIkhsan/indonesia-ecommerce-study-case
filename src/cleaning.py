from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

NUMERIC_COLUMNS = [
    "Jumlah Item",
    "Jumlah Retur",
    "Diskon (IDR)",
    "Ongkir Pembeli (IDR)",
    "Subsidi Ongkir (IDR)",
    "Total Pembayaran (IDR)",
    "Estimasi Ongkir (IDR)",
]


@dataclass
class QualityReport:
    initial_rows: int
    valid_rows: int
    missing_values: int
    duplicate_ids: int
    invalid_rows: int
    excluded_reasons: dict[str, int]


def clean_sales_data(frame: pd.DataFrame) -> tuple[pd.DataFrame, QualityReport]:
    initial_rows = len(frame)
    working = frame.copy()

    missing_values = int(working.isna().sum().sum())
    if "Waktu Dibuat" in working.columns:
        missing_dates = working["Tanggal Pesanan"].isna()
        working.loc[missing_dates, "Tanggal Pesanan"] = (
            working.loc[missing_dates, "Waktu Dibuat"].astype(str).str[:10]
        )
    working["Tanggal Pesanan"] = pd.to_datetime(
        working["Tanggal Pesanan"],
        format="mixed",
        dayfirst=True,
        errors="coerce",
    )
    for column in NUMERIC_COLUMNS:
        working[column] = pd.to_numeric(working[column], errors="coerce")

    raw_order_id = working["ID Pesanan"]
    clean_order_id = raw_order_id.where(raw_order_id.notna(), "").astype(str).str.strip()
    missing_order = clean_order_id.eq("")

    duplicate_mask = (~missing_order) & clean_order_id.duplicated(keep="first")
    duplicate_ids = int(duplicate_mask.sum())

    reasons = pd.Series("", index=working.index, dtype="object")
    reasons.loc[missing_order] = "ID pesanan kosong"

    invalid_date = working["Tanggal Pesanan"].isna()
    reasons = reasons.mask(invalid_date & reasons.eq(""), "Tanggal pesanan tidak valid")

    invalid_payment = working["Total Pembayaran (IDR)"].isna()
    reasons = reasons.mask(invalid_payment & reasons.eq(""), "Total pembayaran tidak valid")

    negative_values = working[NUMERIC_COLUMNS].lt(0).any(axis=1)
    reasons = reasons.mask(negative_values & reasons.eq(""), "Nilai numerik negatif")

    reasons = reasons.mask(duplicate_mask & reasons.eq(""), "Duplikat ID pesanan")

    text_columns = [
        "Provinsi",
        "Kota/Kabupaten",
        "Kategori Produk",
        "Status Pesanan",
        "Opsi Pengiriman",
        "Metode Pembayaran",
    ]
    for column in text_columns:
        working[column] = working[column].fillna("").astype(str).str.strip()

    working["Provinsi"] = working["Provinsi"].str.title()
    working["Provinsi"] = working["Provinsi"].replace(
        {
            "Dki Jakarta": "DKI Jakarta",
            "Di Yogyakarta": "DI Yogyakarta",
            "Nanggroe Aceh Darussalam (Nad)": "Nanggroe Aceh Darussalam (NAD)",
            "Nusa Tenggara Barat (Ntb)": "Nusa Tenggara Barat (NTB)",
            "Nusa Tenggara Timur (Ntt)": "Nusa Tenggara Timur (NTT)",
        }
    )
    working["Kota/Kabupaten"] = working["Kota/Kabupaten"].str.title()
    working["Metode Pembayaran"] = working["Metode Pembayaran"].replace("", "Tidak diketahui")
    payment_labels = working["Metode Pembayaran"].str.lower().str.replace(" ", "", regex=False)
    cod_labels = ["cod", "cod(bayarditempat)", "cashondelivery"]
    working.loc[payment_labels.isin(cod_labels), "Metode Pembayaran"] = "COD"
    working.loc[
        payment_labels.isin(["saldoshopeepay", "shopeepay"]), "Metode Pembayaran"
    ] = "ShopeePay"
    working.loc[payment_labels.isin(["onlinepayment"]), "Metode Pembayaran"] = "Pembayaran Online"
    working.loc[payment_labels.isin(["spaylater"]), "Metode Pembayaran"] = "SPayLater"
    working.loc[payment_labels.eq("seabankbayarinstan"), "Metode Pembayaran"] = "SeaBank"

    status_text = working["Status Pesanan"]
    status_labels = status_text.str.lower()
    working["Status Pesanan"] = "Status Lainnya"
    working.loc[status_labels.eq("selesai"), "Status Pesanan"] = "Selesai"
    working.loc[status_labels.eq("batal"), "Status Pesanan"] = "Dibatalkan"
    working.loc[status_labels.eq("sedang dikirim"), "Status Pesanan"] = "Dalam Pengiriman"
    working.loc[status_labels.eq("telah dikirim"), "Status Pesanan"] = "Terkirim"
    working.loc[
        status_labels.str.startswith("pesanan diterima"), "Status Pesanan"
    ] = "Diterima (masa pengembalian)"

    working["ID Pesanan"] = clean_order_id
    working["Bulan Mulai"] = working["Tanggal Pesanan"].dt.to_period("M").dt.to_timestamp()
    working["Bulan"] = working["Tanggal Pesanan"].dt.strftime("%Y-%m")

    valid_mask = reasons.eq("")
    clean = working.loc[valid_mask].copy()

    excluded_reasons = (
        reasons.loc[~reasons.eq("")].value_counts().sort_values(ascending=False).to_dict()
    )
    report = QualityReport(
        initial_rows=initial_rows,
        valid_rows=len(clean),
        missing_values=missing_values,
        duplicate_ids=duplicate_ids,
        invalid_rows=initial_rows - len(clean),
        excluded_reasons=excluded_reasons,
    )
    return clean, report
