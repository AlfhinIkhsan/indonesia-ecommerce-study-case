import json
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from src.cleaning import NUMERIC_COLUMNS, QualityReport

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


def load_clean_cache(
    csv_path: str | Path,
    quality_path: str | Path,
) -> tuple[pd.DataFrame, QualityReport]:
    csv_file = Path(csv_path)
    quality_file = Path(quality_path)
    if not csv_file.exists() or not quality_file.exists():
        raise FileNotFoundError(
            f"Cache data tidak lengkap: {csv_file} dan {quality_file} harus tersedia."
        )

    frame = pd.read_csv(csv_file, compression="gzip", keep_default_na=False)
    for column in ("Tanggal Pesanan", "Bulan Mulai"):
        frame[column] = pd.to_datetime(frame[column], errors="raise")
    for column in NUMERIC_COLUMNS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")

    with quality_file.open(encoding="utf-8") as quality_file_handle:
        quality = QualityReport(**json.load(quality_file_handle))
    return frame, quality
