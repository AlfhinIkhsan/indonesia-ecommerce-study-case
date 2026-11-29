"""Tests for src.data_loader module."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from scripts.build_clean_data import build_clean_cache
from src.cleaning import clean_sales_data
from src.data_loader import (
    REQUIRED_COLUMNS,
    load_clean_cache,
    load_workbook,
    normalize_columns,
)


class TestNormalizeColumns:
    """Tests for normalize_columns."""

    def test_strips_whitespace(self):
        assert normalize_columns(["  Provinsi  "]) == ["Provinsi"]

    def test_collapses_internal_spaces(self):
        assert normalize_columns(["Total   Pembayaran  (IDR)"]) == [
            "Total Pembayaran (IDR)"
        ]

    def test_multiple_columns(self):
        result = normalize_columns(["ID Pesanan", " Tanggal  Pesanan "])
        assert result == ["ID Pesanan", "Tanggal Pesanan"]


class TestLoadWorkbook:
    """Tests for load_workbook."""

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError, match="tidak ditemukan"):
            load_workbook(Path("/nonexistent/path/file.xlsx"))

    def test_loads_default_dataset(self):
        data_path = (
            Path(__file__).resolve().parents[1] / "data" / "Indonesia_ECommerce_Study_Case.xlsx"
        )
        if not data_path.exists():
            pytest.skip("Default dataset not available")
        try:
            frame = load_workbook(data_path)
        except (ImportError, ValueError):
            pytest.skip("openpyxl not installed or file unreadable")
        assert isinstance(frame, pd.DataFrame)
        assert len(frame) > 0
        for col in REQUIRED_COLUMNS:
            assert col in frame.columns, f"Missing column: {col}"

    def test_releases_file_handle_after_load(self, tmp_path: Path):
        target = tmp_path / "sample.xlsx"
        cols = {col: [1] for col in REQUIRED_COLUMNS}
        with pd.ExcelWriter(target, engine="openpyxl") as writer:
            pd.DataFrame(cols).to_excel(writer, sheet_name="Pesanan", index=False)

        frame = load_workbook(target)
        assert len(frame) == 1
        target.unlink()
        assert not target.exists()

    def test_compressed_cache_matches_workbook_cleaning(self, tmp_path: Path):
        data_path = (
            Path(__file__).resolve().parents[1] / "data" / "Indonesia_ECommerce_Study_Case.xlsx"
        )
        raw = load_workbook(data_path)
        expected_frame, expected_quality = clean_sales_data(raw)
        cache_path = tmp_path / "cleaned.csv.gz"
        quality_path = tmp_path / "quality.json"

        build_clean_cache(data_path, cache_path, quality_path)
        actual_frame, actual_quality = load_clean_cache(cache_path, quality_path)

        pd.testing.assert_frame_equal(
            actual_frame.reset_index(drop=True),
            expected_frame.reset_index(drop=True),
            check_dtype=False,
            check_names=True,
        )
        assert actual_quality == expected_quality
