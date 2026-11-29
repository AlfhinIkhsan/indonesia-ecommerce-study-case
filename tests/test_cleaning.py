"""Tests for src.cleaning module."""

from __future__ import annotations

import pandas as pd

from src.cleaning import QualityReport, clean_sales_data


def _make_raw_frame(**overrides) -> pd.DataFrame:
    """Return a minimal valid raw DataFrame, with optional column overrides."""
    defaults = {
        "ID Pesanan": ["ORD-001", "ORD-002", "ORD-003"],
        "Tanggal Pesanan": ["01/01/2025", "15/02/2025", "28/03/2025"],
        "Provinsi": ["DKI Jakarta", "Jawa Barat", "Jawa Timur"],
        "Kota/Kabupaten": ["Jakarta Selatan", "Bandung", "Surabaya"],
        "Kategori Produk": ["Elektronik", "Pakaian", "Perabotan"],
        "Status Pesanan": ["Selesai", "Batal", "Sedang Dikirim"],
        "Alasan Pembatalan": ["", "Berubah pikiran", ""],
        "Opsi Pengiriman": ["Reguler", "Ekonomi", "Kargo"],
        "Metode Pembayaran": ["COD", "Saldo ShopeePay", "Online Payment"],
        "Jumlah Item": [2, 1, 3],
        "Jumlah Retur": [0, 0, 1],
        "Diskon (IDR)": [0, 5000, 10000],
        "Ongkir Pembeli (IDR)": [15000, 10000, 20000],
        "Subsidi Ongkir (IDR)": [5000, 0, 10000],
        "Total Pembayaran (IDR)": [150000, 85000, 320000],
        "Estimasi Ongkir (IDR)": [20000, 10000, 30000],
        "Waktu Dibuat": ["2025-01-01 10:00", "2025-02-15 11:00", "2025-03-28 09:00"],
    }
    defaults.update(overrides)
    return pd.DataFrame(defaults)


class TestCleanSalesData:
    """Tests for the clean_sales_data pipeline."""

    def test_valid_rows_returned(self):
        raw = _make_raw_frame()
        clean, report = clean_sales_data(raw)
        assert len(clean) == 3
        assert report.valid_rows == 3
        assert report.invalid_rows == 0

    def test_missing_order_id_excluded(self):
        raw = _make_raw_frame()
        raw.loc[1, "ID Pesanan"] = ""
        clean, report = clean_sales_data(raw)
        assert report.invalid_rows >= 1
        assert "ID pesanan kosong" in report.excluded_reasons

    def test_invalid_date_excluded(self):
        raw = _make_raw_frame()
        raw.loc[0, "Tanggal Pesanan"] = "not-a-date"
        clean, report = clean_sales_data(raw)
        assert report.invalid_rows >= 1
        assert "Tanggal pesanan tidak valid" in report.excluded_reasons

    def test_missing_date_recovers_from_creation_time_but_invalid_date_does_not(self):
        raw = _make_raw_frame()
        raw.loc[0, "Tanggal Pesanan"] = None
        raw.loc[1, "Tanggal Pesanan"] = "not-a-date"

        clean, report = clean_sales_data(raw)

        assert clean["ID Pesanan"].tolist() == ["ORD-001", "ORD-003"]
        recovered_date = clean.loc[
            clean["ID Pesanan"].eq("ORD-001"), "Tanggal Pesanan"
        ].iloc[0]
        assert recovered_date == pd.Timestamp("2025-01-01")
        assert report.invalid_rows == 1
        assert report.excluded_reasons == {"Tanggal pesanan tidak valid": 1}

    def test_duplicate_ids_excluded(self):
        raw = _make_raw_frame(
            **{"ID Pesanan": ["ORD-001", "ORD-001", "ORD-003"]},
        )
        clean, report = clean_sales_data(raw)
        assert report.duplicate_ids >= 1
        assert "Duplikat ID pesanan" in report.excluded_reasons

    def test_negative_values_excluded(self):
        raw = _make_raw_frame()
        raw.loc[2, "Total Pembayaran (IDR)"] = -100
        clean, report = clean_sales_data(raw)
        assert report.invalid_rows >= 1
        assert "Nilai numerik negatif" in report.excluded_reasons

    def test_status_normalization(self):
        raw = _make_raw_frame()
        clean, _ = clean_sales_data(raw)
        statuses = clean["Status Pesanan"].unique().tolist()
        assert "Selesai" in statuses
        assert "Dibatalkan" in statuses
        assert "Dalam Pengiriman" in statuses
        assert "Diterima (masa pengembalian)" not in statuses

    def test_received_order_status_is_not_mislabeled_as_in_return(self):
        raw = _make_raw_frame(
            **{
                "Status Pesanan": [
                    "Pesanan diterima, Pembeli masih dapat mengajukan "
                    "pengembalian hingga 01/02/2025",
                    "Batal",
                    "Selesai",
                ]
            }
        )

        clean, _ = clean_sales_data(raw)

        assert clean.loc[0, "Status Pesanan"] == "Diterima (masa pengembalian)"

    def test_payment_method_normalization(self):
        raw = _make_raw_frame()
        clean, _ = clean_sales_data(raw)
        methods = clean["Metode Pembayaran"].unique().tolist()
        assert "COD" in methods
        assert "ShopeePay" in methods
        assert "Pembayaran Online" in methods

    def test_quality_report_type(self):
        raw = _make_raw_frame()
        _, report = clean_sales_data(raw)
        assert isinstance(report, QualityReport)
        assert report.initial_rows == 3
        assert isinstance(report.excluded_reasons, dict)

    def test_month_columns_created(self):
        raw = _make_raw_frame()
        clean, _ = clean_sales_data(raw)
        assert "Bulan Mulai" in clean.columns
        assert "Bulan" in clean.columns

    def test_empty_input(self):
        raw = _make_raw_frame()
        raw = raw.head(0)  # empty frame with correct columns
        clean, report = clean_sales_data(raw)
        assert len(clean) == 0
        assert report.initial_rows == 0

    def test_whitespace_duplicate_ids_excluded(self):
        raw = _make_raw_frame(
            **{"ID Pesanan": ["ORD-001", " ORD-001 ", "ORD-003"]},
        )
        clean, report = clean_sales_data(raw)
        assert len(clean) == 2
        assert report.duplicate_ids == 1
        assert "Duplikat ID pesanan" in report.excluded_reasons

    def test_multiple_empty_ids_not_counted_as_duplicates(self):
        raw = _make_raw_frame(
            **{"ID Pesanan": ["", None, "ORD-003"]},
        )
        clean, report = clean_sales_data(raw)
        assert len(clean) == 1
        assert report.duplicate_ids == 0
        assert report.excluded_reasons.get("ID pesanan kosong") == 2
        assert "Duplikat ID pesanan" not in report.excluded_reasons

    def test_province_abbreviations_preserved(self):
        raw = _make_raw_frame(
            Provinsi=[
                "NANGGROE ACEH DARUSSALAM (NAD)",
                "NUSA TENGGARA BARAT (NTB)",
                "NUSA TENGGARA TIMUR (NTT)",
            ]
        )
        clean, _ = clean_sales_data(raw)
        assert clean["Provinsi"].tolist() == [
            "Nanggroe Aceh Darussalam (NAD)",
            "Nusa Tenggara Barat (NTB)",
            "Nusa Tenggara Timur (NTT)",
        ]
