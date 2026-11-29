from collections.abc import Iterable
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = [
    "ID Pesanan",
    "Tanggal Pesanan",
    "Provinsi",
    "Kota/Kabupaten",
    "Kategori Produk",
    "Status Pesanan",
    "Alasan Pembatalan",
    "Opsi Pengiriman",
    "Metode Pembayaran",
    "Jumlah Item",
    "Jumlah Retur",
    "Diskon (IDR)",
    "Ongkir Pembeli (IDR)",
    "Subsidi Ongkir (IDR)",
    "Total Pembayaran (IDR)",
    "Estimasi Ongkir (IDR)",
    "Waktu Dibuat",
]


def normalize_columns(columns: Iterable[str]) -> list[str]:
    return [" ".join(str(column).strip().split()) for column in columns]


def load_workbook(file_path: str | Path, sheet_name: str = "Pesanan") -> pd.DataFrame:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Workbook tidak ditemukan: {path}")

    try:
        with pd.ExcelFile(path) as workbook:
            if sheet_name not in workbook.sheet_names:
                available = ", ".join(workbook.sheet_names)
                raise ValueError(
                    f"Sheet '{sheet_name}' tidak ditemukan. Sheet tersedia: {available}."
                )
            try:
                frame = workbook.parse(sheet_name)
            except Exception as exc:
                raise ValueError(f"Sheet '{sheet_name}' tidak dapat dibaca.") from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(
            "File Excel tidak dapat dibaca. Pastikan file berformat .xlsx yang valid."
        ) from exc

    frame.columns = normalize_columns(frame.columns)
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(
            "Kolom wajib tidak ditemukan: " + ", ".join(missing)
            + ". Pastikan workbook dataset studi kasus tersedia."
        )
    return frame
