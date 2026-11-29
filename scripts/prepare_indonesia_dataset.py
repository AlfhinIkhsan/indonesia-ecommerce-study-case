"""Download the Kaggle Indonesia E-Commerce Sales dataset and prepare the workbook.

Usage::

    python scripts/prepare_indonesia_dataset.py

The script downloads the dataset ZIP from Kaggle, extracts the CSV, maps the
columns to Indonesian labels, and writes an Excel workbook to
``data/Indonesia_ECommerce_Study_Case.xlsx``.

Requirements:
    - Internet connection (Kaggle public API, no authentication required for
      CC0 datasets).
    - ``pandas`` and ``openpyxl`` installed.
"""

from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "Indonesia_ECommerce_Study_Case.xlsx"
SOURCE_URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "zkyfauzi/indonesia-ecommerce-sales"
)
SOURCE_FILE = "indonesia_ecommerce_sales_challenging.csv"


def _download_zip(url: str, timeout: int = 90) -> ZipFile:
    """Download *url* and return it as a :class:`ZipFile`."""
    try:
        with urlopen(url, timeout=timeout) as response:  # noqa: S310
            data = BytesIO(response.read())
    except HTTPError as exc:
        print(
            f"[ERROR] Kaggle mengembalikan HTTP {exc.code}. "
            "Pastikan dataset tersedia dan koneksi internet aktif.",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
    except URLError as exc:
        print(
            f"[ERROR] Tidak dapat terhubung ke Kaggle: {exc.reason}. "
            "Periksa koneksi internet.",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc

    try:
        return ZipFile(data)
    except BadZipFile as exc:
        print(
            "[ERROR] File yang diunduh bukan arsip ZIP yang valid.",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc


def main() -> None:
    print(f"Mengunduh dataset dari {SOURCE_URL} …")
    archive = _download_zip(SOURCE_URL)

    if SOURCE_FILE not in archive.namelist():
        print(
            f"[ERROR] File '{SOURCE_FILE}' tidak ditemukan dalam arsip. "
            f"Isi arsip: {', '.join(archive.namelist())}",
            file=sys.stderr,
        )
        raise SystemExit(1)

    with archive.open(SOURCE_FILE) as source_file:
        source = pd.read_csv(source_file, sep=";", encoding="utf-8")

    orders = pd.DataFrame(
        {
            "ID Pesanan": source["order_id"],
            "Tanggal Pesanan": source["order_date"],
            "Provinsi": source["Provinsi"],
            "Kota/Kabupaten": source["Kota/Kabupaten"],
            "Kategori Produk": source["product_categories"],
            "Jumlah Kategori": source["num_product_categories"],
            "Status Pesanan": source["Status Pesanan"],
            "Alasan Pembatalan": source["Alasan Pembatalan"],
            "Opsi Pengiriman": source["Opsi Pengiriman"],
            "Metode Pembayaran": source["Metode Pembayaran"],
            "Jumlah Item": source["total_qty"],
            "Jumlah Retur": source["total_returned_qty"],
            "Diskon (IDR)": source["Total Diskon"],
            "Ongkir Pembeli (IDR)": source["Ongkos Kirim Dibayar oleh Pembeli"],
            "Subsidi Ongkir (IDR)": source["Estimasi Potongan Biaya Pengiriman"],
            "Total Pembayaran (IDR)": source["Total Pembayaran"],
            "Estimasi Ongkir (IDR)": source["Perkiraan Ongkos Kirim"],
            "Waktu Dibuat": source["Waktu Pesanan Dibuat"],
        }
    )
    dates = pd.to_datetime(
        orders["Tanggal Pesanan"], format="mixed", dayfirst=True, errors="coerce"
    )
    min_dt, max_dt = dates.min(), dates.max()
    date_range = (
        f"{min_dt:%Y-%m-%d} sampai {max_dt:%Y-%m-%d}"
        if pd.notna(min_dt) and pd.notna(max_dt)
        else "Tidak tersedia"
    )
    notes = pd.DataFrame(
        [
            ("Dataset", "Indonesia E-Commerce Sales"),
            ("Sumber Kaggle", "https://www.kaggle.com/datasets/zkyfauzi/indonesia-ecommerce-sales"),
            ("Pemilik dataset", "ZkyFauzi"),
            ("Lisensi", "CC0: Public Domain (sebagaimana dicantumkan Kaggle)"),
            ("Jumlah baris sumber", len(orders)),
            ("Periode tanggal valid", date_range),
            ("Mata uang", "Rupiah (IDR)"),
            (
                "Karakter data",
                "Data sintetis untuk latihan preprocessing, bukan transaksi bisnis nyata.",
            ),
            (
                "Pembersihan pada aplikasi",
                "Tanggal invalid dikeluarkan; variasi label pembayaran dan status dinormalisasi.",
            ),
            (
                "Keterbatasan",
                (
                    "Data tidak menyediakan harga modal atau laba. "
                    "Nilai pembayaran bukan metrik profit."
                ),
            ),
        ],
        columns=["Informasi", "Keterangan"],
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        orders.to_excel(writer, sheet_name="Pesanan", index=False)
        notes.to_excel(writer, sheet_name="Sumber", index=False)
        order_sheet = writer.sheets["Pesanan"]
        order_sheet.freeze_panes = "A2"
        order_sheet.auto_filter.ref = order_sheet.dimensions
        order_sheet.column_dimensions["E"].width = 45
        order_sheet.column_dimensions["H"].width = 58
        order_sheet.column_dimensions["I"].width = 48
        writer.sheets["Sumber"].column_dimensions["A"].width = 32
        writer.sheets["Sumber"].column_dimensions["B"].width = 96

    print(f"✓ Berhasil menyiapkan {len(orders):,} baris pesanan → {OUTPUT}")


if __name__ == "__main__":
    main()
