"""Tests for src.analysis module."""

from __future__ import annotations

import pandas as pd
import pytest

from src.analysis import (
    calculate_kpis,
    category_counts,
    filter_data,
    format_idr,
    format_number_id,
    generate_insights,
)


def _make_clean_frame() -> pd.DataFrame:
    """Return a minimal cleaned DataFrame suitable for analysis functions."""
    return pd.DataFrame(
        {
            "ID Pesanan": ["ORD-001", "ORD-002", "ORD-003", "ORD-004"],
            "Tanggal Pesanan": pd.to_datetime(
                ["2025-01-10", "2025-02-15", "2025-03-20", "2025-04-05"]
            ),
            "Provinsi": ["DKI Jakarta", "Jawa Barat", "DKI Jakarta", "Jawa Timur"],
            "Kategori Produk": [
                "Elektronik",
                "Pakaian, Elektronik",
                "Perabotan",
                "Pakaian",
            ],
            "Status Pesanan": ["Selesai", "Selesai", "Dibatalkan", "Selesai"],
            "Metode Pembayaran": ["COD", "ShopeePay", "COD", "SPayLater"],
            "Jumlah Item": [2, 1, 3, 1],
            "Jumlah Retur": [0, 0, 0, 1],
            "Total Pembayaran (IDR)": [150_000, 85_000, 0, 320_000],
        }
    )


class TestCalculateKPIs:
    """Tests for calculate_kpis."""

    def test_total_orders(self):
        frame = _make_clean_frame()
        kpis = calculate_kpis(frame)
        assert kpis["total_orders"] == 4

    def test_payment_total(self):
        frame = _make_clean_frame()
        kpis = calculate_kpis(frame)
        assert kpis["payment_total"] == 555_000
        assert kpis["paid_orders"] == 3

    def test_completed_orders(self):
        frame = _make_clean_frame()
        kpis = calculate_kpis(frame)
        assert kpis["completed_orders"] == 3

    def test_cancellation_rate(self):
        frame = _make_clean_frame()
        kpis = calculate_kpis(frame)
        assert kpis["cancellation_rate"] == pytest.approx(0.25)

    def test_returned_units(self):
        frame = _make_clean_frame()
        kpis = calculate_kpis(frame)
        assert kpis["returned_units"] == 1

    def test_average_payment_excludes_zero(self):
        frame = _make_clean_frame()
        kpis = calculate_kpis(frame)
        # 3 orders have payment > 0
        assert kpis["average_payment"] == pytest.approx(555_000 / 3)

    def test_empty_frame(self):
        frame = _make_clean_frame().head(0)
        kpis = calculate_kpis(frame)
        assert kpis["total_orders"] == 0
        assert kpis["cancellation_rate"] == 0.0
        assert kpis["average_payment"] == 0.0


class TestCategoryCounts:
    """Tests for category_counts (comma-separated multi-category support)."""

    def test_basic_counts(self):
        frame = _make_clean_frame()
        counts = category_counts(frame)
        # "Elektronik" appears in ORD-001 and ORD-002 → 2
        assert counts["Elektronik"] == 2
        # "Pakaian" appears in ORD-002 and ORD-004 → 2
        assert counts["Pakaian"] == 2
        # "Perabotan" appears in ORD-003 → 1
        assert counts["Perabotan"] == 1

    def test_multi_category_row(self):
        frame = _make_clean_frame()
        counts = category_counts(frame)
        # ORD-002 has "Pakaian, Elektronik" — both should be counted
        assert "Elektronik" in counts.index
        assert "Pakaian" in counts.index

    def test_sorted_descending(self):
        frame = _make_clean_frame()
        counts = category_counts(frame)
        values = counts.values.tolist()
        assert values == sorted(values, reverse=True)


class TestFilterData:
    """Tests for filter_data."""

    def test_no_filters(self):
        frame = _make_clean_frame()
        result = filter_data(frame, None, None)
        assert len(result) == len(frame)

    def test_date_range(self):
        frame = _make_clean_frame()
        result = filter_data(frame, "2025-02-01", "2025-03-31")
        assert len(result) == 2  # ORD-002, ORD-003

    def test_province_filter(self):
        frame = _make_clean_frame()
        result = filter_data(frame, None, None, provinces=["DKI Jakarta"])
        assert len(result) == 2  # ORD-001, ORD-003

    def test_category_filter_multi_value(self):
        """Verify that the category filter matches comma-separated values."""
        frame = _make_clean_frame()
        result = filter_data(frame, None, None, categories=["Elektronik"])
        # Should match ORD-001 ("Elektronik") AND ORD-002 ("Pakaian, Elektronik")
        assert len(result) == 2
        assert set(result["ID Pesanan"]) == {"ORD-001", "ORD-002"}

    def test_category_filter_no_false_match(self):
        """Ensure partial category names do not cause false matches."""
        frame = _make_clean_frame()
        result = filter_data(frame, None, None, categories=["Elektro"])
        assert len(result) == 0

    def test_category_filter_exact_token_match(self):
        """Ensure 'Mangkok' does not match 'Mangkok Sambal / Saus'."""
        frame = pd.DataFrame(
            {
                "ID Pesanan": ["ORD-1", "ORD-2", "ORD-3"],
                "Tanggal Pesanan": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03"]),
                "Provinsi": ["DKI Jakarta", "DKI Jakarta", "DKI Jakarta"],
                "Kategori Produk": [
                    "Mangkok",
                    "Mangkok Sambal / Saus",
                    "Piring, Mangkok",
                ],
                "Status Pesanan": ["Selesai", "Selesai", "Selesai"],
                "Metode Pembayaran": ["COD", "COD", "COD"],
                "Jumlah Item": [1, 1, 1],
                "Jumlah Retur": [0, 0, 0],
                "Total Pembayaran (IDR)": [10_000, 20_000, 30_000],
            }
        )
        result = filter_data(frame, None, None, categories=["Mangkok"])
        assert set(result["ID Pesanan"]) == {"ORD-1", "ORD-3"}

    def test_category_counts_ignores_empty_tokens(self):
        frame = pd.DataFrame(
            {
                "ID Pesanan": ["ORD-1", "ORD-2"],
                "Kategori Produk": ["", "Elektronik, "],
            }
        )
        counts = category_counts(frame)
        assert list(counts.index) == ["Elektronik"]
        assert counts["Elektronik"] == 1

    def test_generate_insights_and_format_idr(self):
        assert format_idr(150000) == "Rp 150.000"
        assert format_number_id(5415) == "5.415"
        frame = _make_clean_frame()
        text = generate_insights(frame)
        assert "Jawa Timur" in text
        assert "COD" in text
        assert "25,00%" in text
        assert "2 pesanan" in text
        assert "Tidak terdapat pesanan" in generate_insights(frame.head(0))

    def test_payment_method_filter(self):
        frame = _make_clean_frame()
        result = filter_data(frame, None, None, payment_methods=["COD"])
        assert len(result) == 2  # ORD-001, ORD-003

    def test_combined_filters(self):
        frame = _make_clean_frame()
        result = filter_data(
            frame, "2025-01-01", "2025-12-31",
            provinces=["DKI Jakarta"],
            payment_methods=["COD"],
        )
        assert len(result) == 2
